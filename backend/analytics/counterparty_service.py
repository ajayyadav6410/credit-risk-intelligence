from sqlalchemy import text
from extensions import db


def get_counterparty_exposure(as_of_date=None, portfolio_id=None):
    query = text("""
        WITH selected_date AS (
            SELECT COALESCE(
                CAST(:as_of_date AS DATE),
                MAX(as_of_date)
            ) AS report_date
            FROM daily_exposures
        )
        SELECT
            cp.counterparty_id,
            cp.legal_name,
            cp.sector,
            cp.risk_rating,
            de.currency,
            de.as_of_date,
            COUNT(DISTINCT cf.facility_id) AS facility_count,
            SUM(cf.approved_limit) AS approved_limit,
            SUM(de.outstanding_amount) AS outstanding,
            SUM(de.overdue_amount) AS overdue,
            CASE
                WHEN SUM(cf.approved_limit) = 0 THEN 0
                ELSE ROUND(
                    SUM(de.outstanding_amount) * 100.0
                    / SUM(cf.approved_limit), 2
                )
            END AS utilization_percent
        FROM counterparties cp
        JOIN credit_facilities cf
            ON cf.counterparty_id = cp.counterparty_id
        JOIN daily_exposures de
            ON de.facility_id = cf.facility_id
        CROSS JOIN selected_date sd
        WHERE cp.is_active = TRUE
          AND cf.status = 'ACTIVE'
          AND de.as_of_date = sd.report_date
          AND de.currency = cf.currency
          AND (
              CAST(:portfolio_id AS UUID) IS NULL
              OR EXISTS (
                  SELECT 1
                  FROM portfolio_facilities pf
                  WHERE pf.facility_id = cf.facility_id
                    AND pf.portfolio_id = CAST(:portfolio_id AS UUID)
              )
          )
        GROUP BY
            cp.counterparty_id,
            cp.legal_name,
            cp.sector,
            cp.risk_rating,
            de.currency,
            de.as_of_date
        ORDER BY outstanding DESC
    """)

    rows = db.session.execute(
        query,
        {
            "as_of_date": as_of_date,
            "portfolio_id": str(portfolio_id) if portfolio_id else None
        }
    ).mappings().all()

    return [dict(row) for row in rows]