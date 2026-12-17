from sqlalchemy import text
from extensions import db


def get_portfolio_exposure(as_of_date=None, portfolio_id=None):
    query = text("""
        WITH selected_date AS (
            SELECT COALESCE(
                CAST(:as_of_date AS DATE),
                MAX(as_of_date)
            ) AS report_date
            FROM daily_exposures
        )
        SELECT
            p.portfolio_id,
            p.portfolio_name,
            de.currency,
            de.as_of_date,
            COUNT(DISTINCT cf.facility_id) AS facility_count,
            SUM(cf.approved_limit) AS approved_limit,
            SUM(de.outstanding_amount) AS outstanding,
            SUM(cf.approved_limit - de.outstanding_amount)
                AS available_credit,
            SUM(de.overdue_amount) AS overdue,
            CASE
                WHEN SUM(cf.approved_limit) = 0 THEN 0
                ELSE ROUND(
                    SUM(de.outstanding_amount) * 100.0
                    / SUM(cf.approved_limit), 2
                )
            END AS utilization_percent
        FROM portfolios p
        JOIN portfolio_facilities pf
            ON pf.portfolio_id = p.portfolio_id
        JOIN credit_facilities cf
            ON cf.facility_id = pf.facility_id
        JOIN daily_exposures de
            ON de.facility_id = cf.facility_id
        CROSS JOIN selected_date sd
        WHERE p.is_active = TRUE
          AND cf.status = 'ACTIVE'
          AND de.as_of_date = sd.report_date
          AND de.currency = cf.currency
          AND (
              CAST(:portfolio_id AS UUID) IS NULL
              OR p.portfolio_id = CAST(:portfolio_id AS UUID)
          )
        GROUP BY
            p.portfolio_id,
            p.portfolio_name,
            de.currency,
            de.as_of_date
        ORDER BY p.portfolio_name, de.currency
    """)

    rows = db.session.execute(
        query,
        {
            "as_of_date": as_of_date,
            "portfolio_id": str(portfolio_id) if portfolio_id else None
        }
    ).mappings().all()

    return [dict(row) for row in rows]