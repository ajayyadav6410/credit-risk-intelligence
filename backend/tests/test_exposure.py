import os
import pytest
from sqlalchemy import text

from app import create_app
from extensions import db


DEMO_USER_ID = "3ba60340-83c5-46dd-a341-b0cf5437ae81"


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


def get_assigned_portfolio_id(app):
    with app.app_context():
        result = db.session.execute(
            text("""
                SELECT p.portfolio_id::text
                FROM portfolios p
                JOIN user_portfolios up
                  ON up.portfolio_id = p.portfolio_id
                WHERE up.user_id = CAST(:user_id AS uuid)
                  AND p.is_active = TRUE
                LIMIT 1
            """),
            {"user_id": DEMO_USER_ID},
        ).scalar_one_or_none()

        return result


def test_exposure_requires_portfolio_id(client):
    response = client.get("/api/analytics/exposure")
    assert response.status_code == 400


def test_exposure_returns_assigned_portfolio_data(client, app):
    portfolio_id = get_assigned_portfolio_id(app)
    assert portfolio_id is not None, "Demo user has no assigned active portfolio"

    response = client.get(
        "/api/analytics/exposure",
        query_string={"portfolio_id": portfolio_id},
    )

    assert response.status_code == 200
    payload = response.get_json()

    assert payload is not None
    assert payload.get("status") == "success"
    assert isinstance(payload.get("data"), list)

    for row in payload["data"]:
        for field in (
            "facility_count",
            "total_approved_limit",
            "total_outstanding",
            "available_credit",
            "total_overdue",
        ):
            if field in row:
                assert float(row[field]) >= 0, f"Negative value in {field}"


def test_exposure_rejects_invalid_portfolio_id(client):
    response = client.get(
        "/api/analytics/exposure",
        query_string={"portfolio_id": "not-a-valid-uuid"},
    )
    assert response.status_code in (400, 404)