from pathlib import Path
import pandas as pd
import numpy as np

from sqlalchemy import text
from app import create_app
from extensions import db

OUTPUT_DIR = Path("ml")
OUTPUT_DIR.mkdir(exist_ok=True)
OUTPUT_FILE = OUTPUT_DIR / "credit_risk_features.csv"

QUERY = """
WITH exposure AS (
    SELECT
        facility_id,
        currency,
        MAX(as_of_date) AS as_of_date,
        SUM(outstanding_amount) AS outstanding_amount,
        SUM(overdue_amount) AS overdue_amount
    FROM daily_exposures
    GROUP BY facility_id, currency
),
repayment AS (
    SELECT
        facility_id,
        currency,
        COUNT(*) AS repayment_count,
        COUNT(*) FILTER (WHERE payment_status = 'POSTED') AS posted_count,
        COUNT(*) FILTER (WHERE payment_status = 'PENDING') AS pending_count,
        COUNT(*) FILTER (WHERE payment_status = 'REVERSED') AS reversed_count,
        COALESCE(SUM(amount) FILTER (WHERE payment_status = 'POSTED'), 0) AS posted_amount,
        COALESCE(SUM(amount) FILTER (WHERE payment_status = 'PENDING'), 0) AS pending_amount,
        COALESCE(SUM(amount) FILTER (WHERE payment_status = 'REVERSED'), 0) AS reversed_amount
    FROM repayment_ledger
    GROUP BY facility_id, currency
),
facility_features AS (
    SELECT
        c.counterparty_id,
        c.legal_name,
        c.sector,
        c.country_code,
        c.risk_rating,
        f.facility_id,
        f.facility_type,
        f.status AS facility_status,
        f.currency,
        f.approved_limit,
        COALESCE(e.outstanding_amount, 0) AS outstanding_amount,
        COALESCE(e.overdue_amount, 0) AS overdue_amount,
        COALESCE(r.repayment_count, 0) AS repayment_count,
        COALESCE(r.posted_count, 0) AS posted_count,
        COALESCE(r.pending_count, 0) AS pending_count,
        COALESCE(r.reversed_count, 0) AS reversed_count,
        COALESCE(r.posted_amount, 0) AS posted_amount,
        COALESCE(r.pending_amount, 0) AS pending_amount,
        COALESCE(r.reversed_amount, 0) AS reversed_amount
    FROM counterparties c
    JOIN credit_facilities f
      ON f.counterparty_id = c.counterparty_id
    LEFT JOIN exposure e
      ON e.facility_id = f.facility_id
     AND e.currency = f.currency
    LEFT JOIN repayment r
      ON r.facility_id = f.facility_id
     AND r.currency = f.currency
    WHERE c.is_active = TRUE
      AND f.status = 'ACTIVE'
),
aggregated AS (
    SELECT
        counterparty_id,
        legal_name,
        sector,
        country_code,
        risk_rating,
        currency,
        COUNT(DISTINCT facility_id) AS facility_count,
        SUM(approved_limit) AS total_approved_limit,
        SUM(outstanding_amount) AS total_outstanding,
        SUM(overdue_amount) AS total_overdue,
        SUM(posted_count) AS posted_count,
        SUM(pending_count) AS pending_count,
        SUM(reversed_count) AS reversed_count,
        SUM(posted_amount) AS posted_amount,
        SUM(pending_amount) AS pending_amount,
        SUM(reversed_amount) AS reversed_amount,
        SUM(repayment_count) AS total_repayment_count
    FROM facility_features
    GROUP BY
        counterparty_id, legal_name, sector,
        country_code, risk_rating, currency
)
SELECT
    *,
    total_outstanding / NULLIF(total_approved_limit, 0)
        AS utilization_ratio,
    total_overdue / NULLIF(total_outstanding, 0)
        AS overdue_ratio,
    posted_count::NUMERIC / NULLIF(total_repayment_count, 0)
        AS posted_payment_ratio,
    pending_count::NUMERIC / NULLIF(total_repayment_count, 0)
        AS pending_payment_ratio,
    reversed_count::NUMERIC / NULLIF(total_repayment_count, 0)
        AS reversed_payment_ratio
FROM aggregated
ORDER BY legal_name, currency
"""

def main():
    app = create_app()

    with app.app_context():
        df = pd.read_sql_query(text(QUERY), db.engine)

    print("\n========== FEATURE ENGINEERING ==========")
    print("Rows generated:", len(df))

    if df.empty:
        raise RuntimeError("No eligible active counterparty/facility data found.")

    numeric_columns = [
        "facility_count",
        "total_approved_limit",
        "total_outstanding",
        "total_overdue",
        "posted_count",
        "pending_count",
        "reversed_count",
        "posted_amount",
        "pending_amount",
        "reversed_amount",
        "total_repayment_count",
        "utilization_ratio",
        "overdue_ratio",
        "posted_payment_ratio",
        "pending_payment_ratio",
        "reversed_payment_ratio",
    ]

    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    ratio_columns = [
        "utilization_ratio",
        "overdue_ratio",
        "posted_payment_ratio",
        "pending_payment_ratio",
        "reversed_payment_ratio",
    ]

    print("\n========== DATA QUALITY ==========")
    print("Missing values:")
    print(df[numeric_columns].isna().sum().to_string())

    if (df["total_approved_limit"] <= 0).any():
        raise ValueError("Invalid approved limits found.")

    if (df["total_outstanding"] < 0).any():
        raise ValueError("Negative outstanding amount found.")

    if (df["total_overdue"] < 0).any():
        raise ValueError("Negative overdue amount found.")

    if (df["total_overdue"] > df["total_outstanding"]).any():
        raise ValueError("Overdue amount exceeds outstanding amount.")

    for col in ratio_columns:
        invalid = df[col].dropna()
        if ((invalid < 0) | (invalid > 1)).any():
            raise ValueError(f"Unexpected ratio range: {col}")

    print("\n========== FEATURE SUMMARY ==========")
    print("Currencies:", sorted(df["currency"].dropna().unique().tolist()))
    print("Unique counterparties:", df["counterparty_id"].nunique())
    print("Feature rows:", len(df))
    print("\nRatio statistics:")
    print(df[ratio_columns].describe().round(4).to_string())

    df.to_csv(OUTPUT_FILE, index=False)

    print("\n========== OUTPUT ==========")
    print("Saved:", OUTPUT_FILE.resolve())
    print("Shape:", df.shape)
    print("Columns:", df.columns.tolist())
    print("\nPreview:")
    print(df.head(5).to_string(index=False))
    print("\nFEATURE ENGINEERING SUCCESSFUL")

if __name__ == "__main__":
    main()
