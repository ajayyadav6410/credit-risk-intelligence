from pathlib import Path
import json
import warnings

import joblib
import numpy as np
import pandas as pd

from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore", category=FutureWarning)

BASE_DIR = Path("ml")
INPUT_FILE = BASE_DIR / "credit_risk_features.csv"
MODEL_FILE = BASE_DIR / "credit_risk_kmeans.joblib"
ASSIGNMENT_FILE = BASE_DIR / "credit_risk_clusters.csv"
REPORT_FILE = BASE_DIR / "clustering_evaluation.json"

FEATURES = [
    "facility_count",
    "utilization_ratio",
    "overdue_ratio",
    "posted_payment_ratio",
    "pending_payment_ratio",
    "reversed_payment_ratio",
]

def main():
    print("\n========== CREDIT RISK K-MEANS PIPELINE ==========")

    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Dataset not found: {INPUT_FILE}")

    df = pd.read_csv(INPUT_FILE)

    required = FEATURES + [
        "counterparty_id",
        "legal_name",
        "currency",
        "risk_rating",
    ]

    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    if len(df) < 3:
        raise ValueError("At least 3 rows are required.")

    X = df[FEATURES].apply(pd.to_numeric, errors="coerce")

    if X.isna().any().any():
        raise ValueError("Missing/non-numeric ML features detected.")

    if not np.isfinite(X.to_numpy()).all():
        raise ValueError("Infinite values detected in ML features.")

    print("Input rows:", len(df))
    print("Input features:", len(FEATURES))
    print("Currency amounts excluded from clustering: YES")

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    candidate_results = []

    max_k = min(6, len(df) - 1)

    for k in range(2, max_k + 1):
        candidate = KMeans(
            n_clusters=k,
            random_state=42,
            n_init=20
        )

        labels = candidate.fit_predict(X_scaled)

        if len(set(labels)) < 2:
            continue

        score = silhouette_score(X_scaled, labels)

        candidate_results.append({
            "k": k,
            "silhouette_score": float(score),
            "inertia": float(candidate.inertia_),
        })

    if not candidate_results:
        raise RuntimeError("No valid K-Means configuration found.")

    # Select the configuration with the highest silhouette score.
    best = max(
        candidate_results,
        key=lambda item: item["silhouette_score"]
    )

    best_k = best["k"]

    model = KMeans(
        n_clusters=best_k,
        random_state=42,
        n_init=20
    )

    clusters = model.fit_predict(X_scaled)

    df["cluster_id"] = clusters

    # Transparent relative risk indicator for cluster interpretation.
    # This is NOT a default probability or calibrated risk score.
    centroid_df = pd.DataFrame(
        scaler.inverse_transform(model.cluster_centers_),
        columns=FEATURES
    )

    centroid_df["relative_risk_indicator"] = (
        0.30 * centroid_df["overdue_ratio"]
        + 0.20 * centroid_df["utilization_ratio"]
        + 0.20 * centroid_df["reversed_payment_ratio"]
        + 0.15 * centroid_df["pending_payment_ratio"]
        + 0.15 * (1 - centroid_df["posted_payment_ratio"])
    )

    ordered = centroid_df[
        "relative_risk_indicator"
    ].sort_values().index.tolist()

    cohort_names = {}

    if best_k == 2:
        names = ["Lower Relative Risk", "Higher Relative Risk"]
    elif best_k == 3:
        names = [
            "Lower Relative Risk",
            "Moderate Relative Risk",
            "Higher Relative Risk",
        ]
    else:
        names = [
            "Relative Risk Cohort " + str(i + 1)
            for i in range(best_k)
        ]

    for index, cluster_id in enumerate(ordered):
        cohort_names[cluster_id] = names[index]

    df["risk_cohort"] = df["cluster_id"].map(cohort_names)

    cluster_summary = (
        df.groupby(["cluster_id", "risk_cohort"], as_index=False)
        .agg(
            counterparties=("counterparty_id", "nunique"),
            records=("counterparty_id", "size"),
            avg_utilization=("utilization_ratio", "mean"),
            avg_overdue_ratio=("overdue_ratio", "mean"),
            avg_reversed_ratio=("reversed_payment_ratio", "mean"),
            avg_posted_ratio=("posted_payment_ratio", "mean"),
        )
    )

    df.to_csv(ASSIGNMENT_FILE, index=False)

    artifact = {
        "model": model,
        "scaler": scaler,
        "features": FEATURES,
        "cluster_names": cohort_names,
        "selected_k": best_k,
        "random_state": 42,
        "interpretation": (
            "Relative unsupervised cohorts; not default probabilities."
        ),
    }

    joblib.dump(artifact, MODEL_FILE)

    report = {
        "algorithm": "KMeans",
        "input_rows": int(len(df)),
        "input_features": FEATURES,
        "selected_clusters": int(best_k),
        "best_silhouette_score": best["silhouette_score"],
        "candidate_evaluations": candidate_results,
        "cluster_summary": cluster_summary.to_dict(orient="records"),
        "risk_indicator_definition": {
            "overdue_ratio": 0.30,
            "utilization_ratio": 0.20,
            "reversed_payment_ratio": 0.20,
            "pending_payment_ratio": 0.15,
            "inverse_posted_payment_ratio": 0.15,
        },
        "limitations": [
            "Unsupervised clusters are not default predictions.",
            "Only one exposure snapshot is currently available.",
            "Currency-denominated amounts are excluded from clustering.",
            "Risk cohort names are relative heuristic interpretations.",
        ],
    }

    REPORT_FILE.write_text(
        json.dumps(report, indent=2, default=str),
        encoding="utf-8"
    )

    print("\n========== MODEL EVALUATION ==========")
    print("Algorithm: K-Means")
    print("Selected clusters:", best_k)
    print("Best silhouette score:", round(best["silhouette_score"], 4))

    print("\nCandidate evaluations:")
    for item in candidate_results:
        print(item)

    print("\n========== CLUSTER SUMMARY ==========")
    print(cluster_summary.round(4).to_string(index=False))

    print("\n========== SAVED ARTIFACTS ==========")
    for path in [MODEL_FILE, ASSIGNMENT_FILE, REPORT_FILE]:
        if not path.exists() or path.stat().st_size == 0:
            raise RuntimeError(f"Artifact missing or empty: {path}")
        print(path, "|", path.stat().st_size, "bytes")

    # Reload model and verify predictions.
    loaded = joblib.load(MODEL_FILE)
    reloaded_predictions = loaded["model"].predict(
        loaded["scaler"].transform(X)
    )

    if not np.array_equal(reloaded_predictions, clusters):
        raise RuntimeError("Saved model prediction verification failed.")

    saved_df = pd.read_csv(ASSIGNMENT_FILE)

    if len(saved_df) != len(df):
        raise RuntimeError("Cluster CSV row count mismatch.")

    print("\nModel reload verification: PASSED")
    print("Prediction consistency: PASSED")
    print("CSV row verification: PASSED")
    print("CLUSTERING PIPELINE SUCCESSFUL")

if __name__ == "__main__":
    main()
