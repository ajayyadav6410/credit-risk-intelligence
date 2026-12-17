from sqlalchemy import text
from extensions import db


def get_sector_concentration(as_of_date=None, portfolio_id=None):
    query = text("""
        WITH selected_date AS (
            SELECT COALESCE(
                CAST(:as_of_date AS DATE),
                MAX(as_of_date)
            ) AS report_date
            FROM daily_exposures
        ),
        sector_data AS (
            SELECT
                cp.sector,
                de.currency,
                SUM(de.outstanding_amount) AS sector_exposure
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
            GROUP BY cp.sector, de.currency
        )
        SELECT
            sector,
            currency,
            sector_exposure,
            SUM(sector_exposure) OVER (
                PARTITION BY currency
            ) AS total_exposure,
            CASE
                WHEN SUM(sector_exposure) OVER (
                    PARTITION BY currency
                ) = 0 THEN 0
                ELSE ROUND(
                    sector_exposure * 100.0 /
                    SUM(sector_exposure) OVER (
                        PARTITION BY currency
                    ), 2
                )
            END AS concentration_percent
        FROM sector_data
        ORDER BY currency, sector_exposure DESC
    """)

    rows = db.session.execute(
        query,
        {
            "as_of_date": as_of_date,
            "portfolio_id": str(portfolio_id) if portfolio_id else None
        }
    ).mappings().all()

    return [dict(row) for row in rows]