from datetime import date
from sqlalchemy import text

from extensions import db


SNAPSHOT_DATE = date(2026, 12, 14)


def _validate_date(value, field_name):
    """Require a Python date object."""
    if not isinstance(value, date):
        raise ValueError(f"{field_name} must be a datetime.date object.")


def _execute_query(query, params):
    """Execute parameterized SQL and return mapping rows."""
    result = db.session.execute(text(query), params)
    return [dict(row) for row in result.mappings().all()]


def get_repayment_inflows(portfolio_id, start_date, end_date):
    """
    Return monthly confirmed repayment inflows by currency.

    Only POSTED payments are included.
    PENDING and REVERSED payments are excluded.
    Amounts in different currencies are never combined.
    """
    if not portfolio_id:
        raise ValueError("portfolio_id is required.")

    _validate_date(start_date, "start_date")
    _validate_date(end_date, "end_date")

    if start_date > end_date:
        raise ValueError("start_date cannot be after end_date.")

    query = """
        SELECT
            DATE_TRUNC('month', r.payment_date)::date AS payment_month,
            r.currency,
            COUNT(*) AS payment_count,
            SUM(r.amount) AS posted_inflow
        FROM repayment_ledger AS r
        INNER JOIN portfolio_facilities AS pf
            ON pf.facility_id = r.facility_id
        WHERE pf.portfolio_id = :portfolio_id
          AND r.payment_status = 'POSTED'
          AND r.payment_date >= :start_date
          AND r.payment_date <= :end_date
        GROUP BY
            DATE_TRUNC('month', r.payment_date)::date,
            r.currency
        ORDER BY payment_month, r.currency;
    """

    rows = _execute_query(
        query,
        {
            "portfolio_id": portfolio_id,
            "start_date": start_date,
            "end_date": end_date,
        },
    )

    return {
        "portfolio_id": str(portfolio_id),
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "payment_status_included": "POSTED",
        "excluded_statuses": ["PENDING", "REVERSED"],
        "currency_note": "Amounts are reported separately by currency.",
        "inflows": rows,
    }


def get_facility_maturity_ladder(
    portfolio_id,
    as_of_date=SNAPSHOT_DATE,
):
    """
    Return an outstanding-exposure maturity ladder by currency.

    Uses the latest available exposure snapshot on or before as_of_date.
    Facilities without a matching exposure snapshot remain visible,
    with exposure_observation_count = 0.
    """
    if not portfolio_id:
        raise ValueError("portfolio_id is required.")

    _validate_date(as_of_date, "as_of_date")

    query = """
        WITH portfolio_active_facilities AS (
            SELECT
                cf.facility_id,
                cf.currency,
                cf.maturity_date
            FROM credit_facilities AS cf
            INNER JOIN portfolio_facilities AS pf
                ON pf.facility_id = cf.facility_id
            WHERE pf.portfolio_id = :portfolio_id
              AND cf.status = 'ACTIVE'
        ),
        latest_exposure AS (
            SELECT DISTINCT ON (de.facility_id)
                de.facility_id,
                de.as_of_date,
                de.outstanding_amount,
                de.overdue_amount
            FROM daily_exposures AS de
            INNER JOIN portfolio_active_facilities AS paf
                ON paf.facility_id = de.facility_id
            WHERE de.as_of_date <= :as_of_date
            ORDER BY
                de.facility_id,
                de.as_of_date DESC
        ),
        facility_buckets AS (
            SELECT
                paf.facility_id,
                paf.currency,
                paf.maturity_date,
                le.as_of_date AS exposure_as_of_date,
                le.outstanding_amount,
                le.overdue_amount,
                CASE
                    WHEN paf.maturity_date < :as_of_date
                        THEN 'MATURED'
                    WHEN paf.maturity_date < :as_of_date + 30
                        THEN '0_TO_29_DAYS'
                    WHEN paf.maturity_date < :as_of_date + 90
                        THEN '30_TO_89_DAYS'
                    ELSE '90_DAYS_OR_MORE'
                END AS maturity_bucket
            FROM portfolio_active_facilities AS paf
            LEFT JOIN latest_exposure AS le
                ON le.facility_id = paf.facility_id
        )
        SELECT
            currency,
            maturity_bucket,
            COUNT(*) AS facility_count,
            COUNT(exposure_as_of_date) AS exposure_observation_count,
            SUM(outstanding_amount) AS outstanding_amount,
            SUM(overdue_amount) AS overdue_amount,
            MIN(exposure_as_of_date) AS oldest_exposure_date,
            MAX(exposure_as_of_date) AS latest_exposure_date
        FROM facility_buckets
        GROUP BY currency, maturity_bucket
        ORDER BY
            currency,
            CASE maturity_bucket
                WHEN 'MATURED' THEN 1
                WHEN '0_TO_29_DAYS' THEN 2
                WHEN '30_TO_89_DAYS' THEN 3
                WHEN '90_DAYS_OR_MORE' THEN 4
            END;
    """

    rows = _execute_query(
        query,
        {
            "portfolio_id": portfolio_id,
            "as_of_date": as_of_date,
        },
    )

    return {
        "portfolio_id": str(portfolio_id),
        "as_of_date": as_of_date.isoformat(),
        "currency_note": "Amounts are reported separately by currency.",
        "exposure_method": (
            "Latest daily exposure per facility on or before the as-of date."
        ),
        "maturity_ladder": rows,
    }