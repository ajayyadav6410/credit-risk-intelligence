from datetime import date
from uuid import UUID

import pytest
from sqlalchemy import text

from app import create_app
from extensions import db
from liquidity.liquidity_service import (
    get_repayment_inflows,
    get_facility_maturity_ladder,
)


PORTFOLIO_ID = UUID("0456ab5f-d45d-4808-9b6f-3009c1d1d5b2")
START_DATE = date(2025, 12, 1)
END_DATE = date(2026, 12, 14)
AS_OF_DATE = date(2026, 12, 14)


@pytest.fixture()
def app():
    application = create_app()
    application.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
    )
    return application


def sql_rows(query, params):
    result = db.session.execute(text(query), params)
    return [dict(row) for row in result.mappings().all()]


def test_repayment_inflows_match_independent_sql(app):
    with app.app_context():
        actual = get_repayment_inflows(
            PORTFOLIO_ID,
            START_DATE,
            END_DATE,
        )

        expected = sql_rows(
            """
            SELECT
                DATE_TRUNC('month', r.payment_date)::date
                    AS payment_month,
                r.currency,
                COUNT(*) AS payment_count,
                SUM(r.amount) AS posted_inflow
            FROM repayment_ledger r
            JOIN portfolio_facilities pf
                ON pf.facility_id = r.facility_id
            WHERE pf.portfolio_id = :portfolio_id
              AND r.payment_status = 'POSTED'
              AND r.payment_date >= :start_date
              AND r.payment_date <= :end_date
            GROUP BY
                DATE_TRUNC('month', r.payment_date)::date,
                r.currency
            ORDER BY payment_month, r.currency
            """,
            {
                "portfolio_id": PORTFOLIO_ID,
                "start_date": START_DATE,
                "end_date": END_DATE,
            },
        )

        actual_rows = actual["inflows"]

        assert len(actual_rows) == len(expected)

        for actual_row, expected_row in zip(
            actual_rows, expected
        ):
            assert actual_row["payment_month"] == expected_row[
                "payment_month"
            ]
            assert actual_row["currency"] == expected_row["currency"]
            assert actual_row["payment_count"] == expected_row[
                "payment_count"
            ]
            assert float(actual_row["posted_inflow"]) == pytest.approx(
                float(expected_row["posted_inflow"]),
                abs=0.01,
            )

        assert actual["payment_status_included"] == "POSTED"
        assert set(actual["excluded_statuses"]) == {
            "PENDING",
            "REVERSED",
        }


def test_maturity_ladder_matches_independent_sql(app):
    with app.app_context():
        actual = get_facility_maturity_ladder(
            PORTFOLIO_ID,
            AS_OF_DATE,
        )

        expected = sql_rows(
            """
            WITH active_facilities AS (
                SELECT
                    cf.facility_id,
                    cf.currency,
                    cf.maturity_date
                FROM credit_facilities cf
                JOIN portfolio_facilities pf
                    ON pf.facility_id = cf.facility_id
                WHERE pf.portfolio_id = :portfolio_id
                  AND cf.status = 'ACTIVE'
            ),
            latest_exposures AS (
                SELECT DISTINCT ON (de.facility_id)
                    de.facility_id,
                    de.as_of_date,
                    de.outstanding_amount,
                    de.overdue_amount
                FROM daily_exposures de
                JOIN active_facilities af
                    ON af.facility_id = de.facility_id
                WHERE de.as_of_date <= :as_of_date
                ORDER BY
                    de.facility_id,
                    de.as_of_date DESC
            ),
            bucketed AS (
                SELECT
                    af.currency,
                    CASE
                        WHEN af.maturity_date < :as_of_date
                            THEN 'MATURED'
                        WHEN af.maturity_date < :as_of_date + 30
                            THEN '0_TO_29_DAYS'
                        WHEN af.maturity_date < :as_of_date + 90
                            THEN '30_TO_89_DAYS'
                        ELSE '90_DAYS_OR_MORE'
                    END AS maturity_bucket,
                    le.as_of_date,
                    le.outstanding_amount,
                    le.overdue_amount
                FROM active_facilities af
                LEFT JOIN latest_exposures le
                    ON le.facility_id = af.facility_id
            )
            SELECT
                currency,
                maturity_bucket,
                COUNT(*) AS facility_count,
                COUNT(as_of_date) AS exposure_observation_count,
                SUM(outstanding_amount) AS outstanding_amount,
                SUM(overdue_amount) AS overdue_amount,
                MIN(as_of_date) AS oldest_exposure_date,
                MAX(as_of_date) AS latest_exposure_date
            FROM bucketed
            GROUP BY currency, maturity_bucket
            ORDER BY currency, maturity_bucket
            """,
            {
                "portfolio_id": PORTFOLIO_ID,
                "as_of_date": AS_OF_DATE,
            },
        )

        actual_rows = actual["maturity_ladder"]

        assert len(actual_rows) == len(expected)

        for actual_row, expected_row in zip(
            actual_rows, expected
        ):
            assert actual_row["currency"] == expected_row["currency"]
            assert actual_row["maturity_bucket"] == expected_row[
                "maturity_bucket"
            ]
            assert actual_row["facility_count"] == expected_row[
                "facility_count"
            ]
            assert actual_row["exposure_observation_count"] == (
                expected_row["exposure_observation_count"]
            )

            for field in ("outstanding_amount", "overdue_amount"):
                assert float(actual_row[field] or 0) == pytest.approx(
                    float(expected_row[field] or 0),
                    abs=0.01,
                )

            assert actual_row["oldest_exposure_date"] == (
                expected_row["oldest_exposure_date"]
            )
            assert actual_row["latest_exposure_date"] == (
                expected_row["latest_exposure_date"]
            )


def test_repayment_inflows_reject_invalid_date_range(app):
    with app.app_context():
        with pytest.raises(ValueError):
            get_repayment_inflows(
                PORTFOLIO_ID,
                date(2026, 12, 14),
                date(2025, 12, 1),
            )


def test_maturity_ladder_rejects_invalid_date(app):
    with app.app_context():
        with pytest.raises(ValueError):
            get_facility_maturity_ladder(
                PORTFOLIO_ID,
                "2026-12-14",
            )