import pytest
from sqlalchemy import text

from app import create_app
from extensions import db


DEMO_USER_ID = "3ba60340-83c5-46dd-a341-b0cf5437ae81"
PORTFOLIO_ID = "0456ab5f-d45d-4808-9b6f-3009c1d1d5b2"
AS_OF_DATE = "2026-12-14"


@pytest.fixture()
def app():
    application = create_app()
    application.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
    )
    yield application


@pytest.fixture()
def client(app):
    with app.test_client() as test_client:
        with test_client.session_transaction() as session:
            session["user_id"] = DEMO_USER_ID
        yield test_client


def sql_rows(app, query, params=None):
    with app.app_context():
        result = db.session.execute(text(query), params or {})
        return [dict(row._mapping) for row in result]


def assert_close(actual, expected, tolerance=0.01):
    assert float(actual) == pytest.approx(
        float(expected), abs=tolerance
    )


def get_payload(response):
    assert response.status_code == 200, response.get_data(as_text=True)
    payload = response.get_json()
    assert payload is not None
    assert payload.get("status") == "success"
    assert isinstance(payload.get("data"), list)
    return payload


# ------------------------------------------------------------
# 6B — EXPOSURE NUMERICAL RECONCILIATION
# Independent SQL aggregation vs Flask API
# ------------------------------------------------------------

def test_exposure_api_matches_sql_aggregation(client, app):
    expected = sql_rows(
        app,
        """
        SELECT
            de.currency,
            de.as_of_date,
            COUNT(*) AS facility_count,
            SUM(cf.approved_limit) AS total_approved_limit,
            SUM(de.outstanding_amount) AS total_outstanding,
            SUM(cf.approved_limit - de.outstanding_amount)
                AS available_credit,
            SUM(de.overdue_amount) AS total_overdue,
            ROUND(
                SUM(de.outstanding_amount) * 100.0
                / NULLIF(SUM(cf.approved_limit), 0), 2
            ) AS utilization_percent,
            ROUND(
                SUM(de.overdue_amount) * 100.0
                / NULLIF(SUM(de.outstanding_amount), 0), 2
            ) AS overdue_percent
        FROM portfolio_facilities pf
        JOIN credit_facilities cf
          ON cf.facility_id = pf.facility_id
        JOIN daily_exposures de
          ON de.facility_id = cf.facility_id
        WHERE pf.portfolio_id = CAST(:portfolio_id AS uuid)
          AND cf.status = 'ACTIVE'
          AND de.as_of_date = CAST(:as_of_date AS date)
          AND cf.currency = de.currency
        GROUP BY de.currency, de.as_of_date
        ORDER BY de.currency
        """,
        {
            "portfolio_id": PORTFOLIO_ID,
            "as_of_date": AS_OF_DATE,
        },
    )

    response = client.get(
        "/api/analytics/exposure",
        query_string={
            "portfolio_id": PORTFOLIO_ID,
            "as_of_date": AS_OF_DATE,
        },
    )
    payload = get_payload(response)

    actual_by_currency = {
        row["currency"]: row for row in payload["data"]
    }
    expected_by_currency = {
        row["currency"]: row for row in expected
    }

    assert actual_by_currency.keys() == expected_by_currency.keys()

    fields = [
        "facility_count",
        "total_approved_limit",
        "total_outstanding",
        "available_credit",
        "total_overdue",
        "utilization_percent",
        "overdue_percent",
    ]

    for currency, expected_row in expected_by_currency.items():
        actual_row = actual_by_currency[currency]

        for field in fields:
            assert_close(
                actual_row[field],
                expected_row[field],
            )


# ------------------------------------------------------------
# 6B — PORTFOLIO API RECONCILIATION
# ------------------------------------------------------------

def test_portfolio_api_matches_exposure_api(client):
    exposure_response = client.get(
        "/api/analytics/exposure",
        query_string={
            "portfolio_id": PORTFOLIO_ID,
            "as_of_date": AS_OF_DATE,
        },
    )
    portfolio_response = client.get(
        f"/api/analytics/portfolio/{PORTFOLIO_ID}",
        query_string={"as_of_date": AS_OF_DATE},
    )

    exposure = get_payload(exposure_response)
    portfolio = get_payload(portfolio_response)

    exposure_by_currency = {
        row["currency"]: row for row in exposure["data"]
    }
    portfolio_by_currency = {
        row["currency"]: row for row in portfolio["data"]
    }

    assert exposure_by_currency.keys() == portfolio_by_currency.keys()

    field_pairs = [
        ("total_approved_limit", "approved_limit"),
        ("total_outstanding", "outstanding"),
        ("available_credit", "available_credit"),
        ("total_overdue", "overdue"),
        ("utilization_percent", "utilization_percent"),
    ]

    for currency, exposure_row in exposure_by_currency.items():
        portfolio_row = portfolio_by_currency[currency]

        for exposure_field, portfolio_field in field_pairs:
            assert_close(
                exposure_row[exposure_field],
                portfolio_row[portfolio_field],
            )


# ------------------------------------------------------------
# 6B — COUNTERPARTY API RECONCILIATION
# ------------------------------------------------------------

def test_counterparty_api_matches_sql(client, app):
    expected = sql_rows(
        app,
        """
        SELECT
            cp.counterparty_id::text AS counterparty_id,
            cp.legal_name,
            cp.sector,
            cp.risk_rating,
            de.currency,
            COUNT(*) AS facility_count,
            SUM(cf.approved_limit) AS approved_limit,
            SUM(de.outstanding_amount) AS outstanding,
            SUM(de.overdue_amount) AS overdue,
            ROUND(
                SUM(de.outstanding_amount) * 100.0
                / NULLIF(SUM(cf.approved_limit), 0), 2
            ) AS utilization_percent
        FROM portfolio_facilities pf
        JOIN credit_facilities cf
          ON cf.facility_id = pf.facility_id
        JOIN daily_exposures de
          ON de.facility_id = cf.facility_id
        JOIN counterparties cp
          ON cp.counterparty_id = cf.counterparty_id
        WHERE pf.portfolio_id = CAST(:portfolio_id AS uuid)
          AND cf.status = 'ACTIVE'
          AND cp.is_active = TRUE
          AND de.as_of_date = CAST(:as_of_date AS date)
          AND cf.currency = de.currency
        GROUP BY
            cp.counterparty_id,
            cp.legal_name,
            cp.sector,
            cp.risk_rating,
            de.currency
        """,
        {
            "portfolio_id": PORTFOLIO_ID,
            "as_of_date": AS_OF_DATE,
        },
    )

    response = client.get(
        "/api/analytics/counterparties",
        query_string={
            "portfolio_id": PORTFOLIO_ID,
            "as_of_date": AS_OF_DATE,
        },
    )
    payload = get_payload(response)

    actual_map = {
        (row["counterparty_id"], row["currency"]): row
        for row in payload["data"]
    }
    expected_map = {
        (row["counterparty_id"], row["currency"]): row
        for row in expected
    }

    assert actual_map.keys() == expected_map.keys()

    fields = [
        "facility_count",
        "approved_limit",
        "outstanding",
        "overdue",
        "utilization_percent",
    ]

    for key, expected_row in expected_map.items():
        actual_row = actual_map[key]

        assert actual_row["legal_name"] == expected_row["legal_name"]
        assert actual_row["sector"] == expected_row["sector"]
        assert actual_row["risk_rating"] == expected_row["risk_rating"]

        for field in fields:
            assert_close(actual_row[field], expected_row[field])


# ------------------------------------------------------------
# 6B — SECTOR CONCENTRATION RECONCILIATION
# ------------------------------------------------------------

def test_sector_api_matches_sql(client, app):
    expected = sql_rows(
        app,
        """
        WITH sector_data AS (
            SELECT
                cp.sector,
                de.currency,
                SUM(de.outstanding_amount) AS sector_exposure
            FROM portfolio_facilities pf
            JOIN credit_facilities cf
              ON cf.facility_id = pf.facility_id
            JOIN daily_exposures de
              ON de.facility_id = cf.facility_id
            JOIN counterparties cp
              ON cp.counterparty_id = cf.counterparty_id
            WHERE pf.portfolio_id = CAST(:portfolio_id AS uuid)
              AND cf.status = 'ACTIVE'
              AND cp.is_active = TRUE
              AND de.as_of_date = CAST(:as_of_date AS date)
              AND cf.currency = de.currency
            GROUP BY cp.sector, de.currency
        ),
        totals AS (
            SELECT
                sector,
                currency,
                sector_exposure,
                SUM(sector_exposure) OVER (
                    PARTITION BY currency
                ) AS total_exposure
            FROM sector_data
        )
        SELECT
            sector,
            currency,
            sector_exposure,
            total_exposure,
            ROUND(
                sector_exposure * 100.0
                / NULLIF(total_exposure, 0), 2
            ) AS concentration_percent
        FROM totals
        """,
        {
            "portfolio_id": PORTFOLIO_ID,
            "as_of_date": AS_OF_DATE,
        },
    )

    response = client.get(
        "/api/analytics/sectors",
        query_string={
            "portfolio_id": PORTFOLIO_ID,
            "as_of_date": AS_OF_DATE,
        },
    )
    payload = get_payload(response)

    actual_map = {
        (row["sector"], row["currency"]): row
        for row in payload["data"]
    }
    expected_map = {
        (row["sector"], row["currency"]): row
        for row in expected
    }

    assert actual_map.keys() == expected_map.keys()

    for key, expected_row in expected_map.items():
        actual_row = actual_map[key]

        for field in (
            "sector_exposure",
            "total_exposure",
            "concentration_percent",
        ):
            assert_close(actual_row[field], expected_row[field])


# ------------------------------------------------------------
# 6C — PORTFOLIO AUTHORIZATION
# ------------------------------------------------------------

def test_unassigned_portfolio_is_forbidden(client, app):
    unassigned_portfolio = sql_rows(
        app,
        """
        SELECT p.portfolio_id::text AS portfolio_id
        FROM portfolios p
        WHERE p.is_active = TRUE
          AND NOT EXISTS (
              SELECT 1
              FROM user_portfolios up
              WHERE up.portfolio_id = p.portfolio_id
                AND up.user_id = CAST(:user_id AS uuid)
          )
        LIMIT 1
        """,
        {"user_id": DEMO_USER_ID},
    )

    if not unassigned_portfolio:
        pytest.skip("No unassigned active portfolio is available")

    portfolio_id = unassigned_portfolio[0]["portfolio_id"]

    response = client.get(
        "/api/analytics/exposure",
        query_string={"portfolio_id": portfolio_id},
    )

    assert response.status_code == 403


# ------------------------------------------------------------
# 6D — INPUT VALIDATION / EDGE CASES
# ------------------------------------------------------------

def test_analytics_rejects_invalid_date(client):
    endpoints = [
        "/api/analytics/exposure",
        "/api/analytics/counterparties",
        "/api/analytics/sectors",
    ]

    for endpoint in endpoints:
        response = client.get(
            endpoint,
            query_string={
                "portfolio_id": PORTFOLIO_ID,
                "as_of_date": "not-a-date",
            },
        )
        assert response.status_code == 400


def test_analytics_requires_portfolio_id(client):
    endpoints = [
        "/api/analytics/exposure",
        "/api/analytics/counterparties",
        "/api/analytics/sectors",
    ]

    for endpoint in endpoints:
        response = client.get(endpoint)
        assert response.status_code == 400


def test_analytics_rejects_invalid_portfolio_uuid(client):
    endpoints = [
        "/api/analytics/exposure",
        "/api/analytics/counterparties",
        "/api/analytics/sectors",
    ]

    for endpoint in endpoints:
        response = client.get(
            endpoint,
            query_string={"portfolio_id": "invalid-uuid"},
        )
        assert response.status_code in (400, 404)


# ------------------------------------------------------------
# 6D — DATA INTEGRITY
# ------------------------------------------------------------

def test_portfolio_snapshot_has_no_duplicate_facility_rows(app):
    rows = sql_rows(
        app,
        """
        SELECT
            cf.facility_id::text AS facility_id,
            de.as_of_date,
            COUNT(*) AS row_count
        FROM portfolio_facilities pf
        JOIN credit_facilities cf
          ON cf.facility_id = pf.facility_id
        JOIN daily_exposures de
          ON de.facility_id = cf.facility_id
        WHERE pf.portfolio_id = CAST(:portfolio_id AS uuid)
          AND cf.status = 'ACTIVE'
          AND de.as_of_date = CAST(:as_of_date AS date)
        GROUP BY cf.facility_id, de.as_of_date
        HAVING COUNT(*) > 1
        """,
        {
            "portfolio_id": PORTFOLIO_ID,
            "as_of_date": AS_OF_DATE,
        },
    )

    assert rows == []


def test_portfolio_snapshot_has_no_invalid_amounts(app):
    rows = sql_rows(
        app,
        """
        SELECT
            cf.facility_id::text AS facility_id
        FROM portfolio_facilities pf
        JOIN credit_facilities cf
          ON cf.facility_id = pf.facility_id
        JOIN daily_exposures de
          ON de.facility_id = cf.facility_id
        WHERE pf.portfolio_id = CAST(:portfolio_id AS uuid)
          AND cf.status = 'ACTIVE'
          AND de.as_of_date = CAST(:as_of_date AS date)
          AND (
              cf.currency <> de.currency
              OR cf.approved_limit < 0
              OR de.outstanding_amount < 0
              OR de.overdue_amount < 0
              OR de.outstanding_amount > cf.approved_limit
          )
        """,
        {
            "portfolio_id": PORTFOLIO_ID,
            "as_of_date": AS_OF_DATE,
        },
    )

    assert rows == []
