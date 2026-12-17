from sqlalchemy import text
from extensions import db


def get_exposure_summary(as_of_date=None, portfolio_id=None):
    query = text("""
        WITH selected_date AS (
            SELECT COALESCE(
                CAST(:as_of_date AS DATE),
                MAX(as_of_date)
            ) AS report_date
            FROM daily_exposures
        ),
        exposure_data AS (
            SELECT
                cf.facility_id,
                cf.approved_limit,
                cf.currency AS facility_currency,
                de.outstanding_amount,
                de.overdue_amount,
                de.currency AS exposure_currency,
                de.as_of_date
            FROM credit_facilities cf
            JOIN daily_exposures de
                ON de.facility_id = cf.facility_id
            CROSS JOIN selected_date sd
            WHERE cf.status = 'ACTIVE'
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
        )
        SELECT
            exposure_currency AS currency,
            as_of_date,
            COUNT(*) AS facility_count,
            SUM(approved_limit) AS total_approved_limit,
            SUM(outstanding_amount) AS total_outstanding,
            SUM(approved_limit - outstanding_amount) AS available_credit,
            SUM(overdue_amount) AS total_overdue,
            CASE
                WHEN SUM(approved_limit) = 0 THEN 0
                ELSE ROUND(
                    SUM(outstanding_amount) * 100.0
                    / SUM(approved_limit), 2
                )
            END AS utilization_percent,
            CASE
                WHEN SUM(outstanding_amount) = 0 THEN 0
                ELSE ROUND(
                    SUM(overdue_amount) * 100.0
                    / SUM(outstanding_amount), 2
                )
            END AS overdue_percent
        FROM exposure_data
        GROUP BY exposure_currency, as_of_date
        ORDER BY exposure_currency
    """)

    rows = db.session.execute(
        query,
        {
            "as_of_date": as_of_date,
            "portfolio_id": str(portfolio_id) if portfolio_id else None
        }
    ).mappings().all()

    return [dict(row) for row in rows]