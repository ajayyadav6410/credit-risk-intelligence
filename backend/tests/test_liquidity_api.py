from datetime import date
from uuid import UUID

from app import create_app
from extensions import db


PORTFOLIO_ID = UUID(
    "0456ab5f-d45d-4808-9b6f-3009c1d1d5b2"
)

USER_ID = UUID(
    "3ba60340-83c5-46dd-a341-b0cf5437ae81"
)


def setup_client():
    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False

    client = app.test_client()

    with client.session_transaction() as session:
        session["user_id"] = str(USER_ID)

    return app, client


def test_repayment_inflows_api_success():
    app, client = setup_client()

    with app.app_context():
        response = client.get(
            f"/api/liquidity/repayment-inflows/{PORTFOLIO_ID}"
            "?start_date=2025-12-01&end_date=2026-12-14"
        )

        assert response.status_code == 200

        body = response.get_json()
        assert body["status"] == "success"
        assert body["portfolio_id"] == str(PORTFOLIO_ID)
        assert "data" in body
        assert "currency_note" in body


def test_maturity_ladder_api_success():
    app, client = setup_client()

    with app.app_context():
        response = client.get(
            f"/api/liquidity/maturity-ladder/{PORTFOLIO_ID}"
            "?as_of_date=2026-12-14"
        )

        assert response.status_code == 200

        body = response.get_json()
        assert body["status"] == "success"
        assert body["portfolio_id"] == str(PORTFOLIO_ID)
        assert "data" in body


def test_repayment_inflows_missing_dates():
    app, client = setup_client()

    with app.app_context():
        response = client.get(
            f"/api/liquidity/repayment-inflows/{PORTFOLIO_ID}"
        )

        assert response.status_code == 400


def test_repayment_inflows_invalid_date():
    app, client = setup_client()

    with app.app_context():
        response = client.get(
            f"/api/liquidity/repayment-inflows/{PORTFOLIO_ID}"
            "?start_date=invalid&end_date=2026-12-14"
        )

        assert response.status_code == 400


def test_repayment_inflows_invalid_date_range():
    app, client = setup_client()

    with app.app_context():
        response = client.get(
            f"/api/liquidity/repayment-inflows/{PORTFOLIO_ID}"
            "?start_date=2026-12-14&end_date=2025-12-01"
        )

        assert response.status_code == 400


def test_maturity_ladder_invalid_date():
    app, client = setup_client()

    with app.app_context():
        response = client.get(
            f"/api/liquidity/maturity-ladder/{PORTFOLIO_ID}"
            "?as_of_date=invalid"
        )

        assert response.status_code == 400


def test_repayment_inflows_requires_authentication():
    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False

    client = app.test_client()

    response = client.get(
        f"/api/liquidity/repayment-inflows/{PORTFOLIO_ID}"
        "?start_date=2025-12-01&end_date=2026-12-14"
    )

    assert response.status_code == 401


def test_maturity_ladder_requires_authentication():
    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False

    client = app.test_client()

    response = client.get(
        f"/api/liquidity/maturity-ladder/{PORTFOLIO_ID}"
    )

    assert response.status_code == 401