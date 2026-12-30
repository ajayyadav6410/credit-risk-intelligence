from flask import Blueprint, jsonify, request, session
from pathlib import Path
from sqlalchemy.exc import SQLAlchemyError
from models import User
from extensions import db
import csv
import math
import joblib
import pandas as pd

ml_bp = Blueprint("ml_api", __name__, url_prefix="/api/ml")

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "ml" / "credit_risk_kmeans.joblib"
CSV_PATH = BASE_DIR / "ml" / "credit_risk_clusters.csv"

FEATURES = [
    "facility_count",
    "utilization_ratio",
    "overdue_ratio",
    "posted_payment_ratio",
    "pending_payment_ratio",
    "reversed_payment_ratio",
]

def authentication_error():
    user_id = session.get("user_id")

    if not user_id:
        return jsonify({
            "status": "unauthorized",
            "message": "Authentication required."
        }), 401

    try:
        user = db.session.get(User, user_id)
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({
            "status": "error",
            "message": "Unable to verify user session."
        }), 503

    if user is None or not user.is_active:
        session.clear()
        return jsonify({
            "status": "unauthorized",
            "message": "User not found or inactive."
        }), 401

    return None

def load_components():
    if not MODEL_PATH.exists():
        raise FileNotFoundError("K-Means model artifact not found.")

    artifact = joblib.load(MODEL_PATH)
    seen = set()

    def walk(obj):
        if id(obj) in seen:
            return
        seen.add(id(obj))
        yield obj

        if isinstance(obj, dict):
            for value in obj.values():
                yield from walk(value)
        elif isinstance(obj, (list, tuple)):
            for value in obj:
                yield from walk(value)
        elif hasattr(obj, "__dict__"):
            for value in vars(obj).values():
                if not isinstance(value, (str, int, float, bool, type(None))):
                    yield from walk(value)

    objects = list(walk(artifact))

    models_found = [
        obj for obj in objects
        if hasattr(obj, "cluster_centers_") and hasattr(obj, "predict")
    ]
    scalers_found = [
        obj for obj in objects
        if hasattr(obj, "mean_") and hasattr(obj, "transform")
    ]

    if not models_found or not scalers_found:
        raise RuntimeError("Fitted K-Means model or scaler not found.")

    model, scaler = models_found[0], scalers_found[0]

    if getattr(model, "n_features_in_", len(FEATURES)) != len(FEATURES):
        raise RuntimeError("Model feature count does not match API feature count.")

    if getattr(scaler, "n_features_in_", len(FEATURES)) != len(FEATURES):
        raise RuntimeError("Scaler feature count does not match API feature count.")

    return model, scaler

def read_clusters():
    if not CSV_PATH.exists():
        raise FileNotFoundError("Cluster CSV not found.")

    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))

@ml_bp.get("/health")
def health():
    error = authentication_error()
    if error:
        return error

    try:
        model, scaler = load_components()
        rows = read_clusters()

        return jsonify({
            "status": "healthy",
            "algorithm": "K-Means",
            "clusters": int(model.n_clusters),
            "features": FEATURES,
            "records": len(rows),
            "model_loaded": True,
            "scaler_loaded": True
        }), 200
    except Exception:
        return jsonify({
            "status": "error",
            "message": "ML model health check failed."
        }), 503

@ml_bp.get("/clusters")
def clusters():
    error = authentication_error()
    if error:
        return error

    try:
        rows = read_clusters()
        return jsonify({
            "status": "success",
            "total_records": len(rows),
            "clusters": rows
        }), 200
    except Exception:
        return jsonify({
            "status": "error",
            "message": "Unable to read cluster data."
        }), 500

@ml_bp.post("/predict")
def predict():
    error = authentication_error()
    if error:
        return error

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict) or not isinstance(payload.get("features"), dict):
        return jsonify({
            "status": "error",
            "message": "Provide a JSON features object."
        }), 400

    values = payload["features"]
    missing = [name for name in FEATURES if name not in values]

    if missing:
        return jsonify({
            "status": "error",
            "message": "Missing required features.",
            "missing_features": missing
        }), 400

    try:
        row = []

        for name in FEATURES:
            value = float(values[name])

            if not math.isfinite(value):
                raise ValueError(f"{name} must be finite.")

            if name.endswith("_ratio") and not 0 <= value <= 1:
                raise ValueError(f"{name} must be between 0 and 1.")

            if name == "facility_count" and value < 0:
                raise ValueError("facility_count cannot be negative.")

            row.append(value)

        model, scaler = load_components()
        input_df = pd.DataFrame([row], columns=FEATURES)
        transformed = scaler.transform(input_df)
        cluster_id = int(model.predict(transformed)[0])

        cohort = None
        for item in read_clusters():
            try:
                if int(float(item["cluster_id"])) == cluster_id:
                    cohort = item.get("risk_cohort")
                    break
            except (ValueError, KeyError):
                continue

        return jsonify({
            "status": "success",
            "algorithm": "K-Means",
            "cluster_id": cluster_id,
            "risk_cohort": cohort or f"Cluster {cluster_id}",
            "warning": "Relative unsupervised cohort; not probability of default."
        }), 200

    except (ValueError, TypeError) as exc:
        return jsonify({
            "status": "error",
            "message": str(exc)
        }), 400
    except Exception:
        return jsonify({
            "status": "error",
            "message": "ML prediction failed."
        }), 503
