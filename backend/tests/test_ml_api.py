import pytest
from uuid import uuid4

from app import create_app
from extensions import db
from models import User


@pytest.fixture()
def app(monkeypatch):
    monkeypatch.setenv("FLASK_ENV", "testing")

    application = create_app()
    application.config["TESTING"] = True
    return application


@pytest.fixture()
def client(app):
    with app.test_client() as test_client:
        yield test_client


def get_csrf_headers(client):
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200

    token = response.get_json()["csrf_token"]
    return {"X-CSRFToken": token}


def create_test_user(email):
    with db.session.begin():
        user = User(
            full_name="ML API Test",
            email=email
        )
        user.set_password("SecureTestPassword123!")
        db.session.add(user)
        db.session.flush()
        user_id = str(user.user_id)

    return user_id


def cleanup_test_user(email):
    with db.session.begin():
        user = User.query.filter_by(email=email).first()
        if user:
            db.session.delete(user)


def test_ml_health_requires_authentication(client):
    response = client.get("/api/ml/health")
    assert response.status_code == 401


def test_ml_clusters_requires_authentication(client):
    response = client.get("/api/ml/clusters")
    assert response.status_code == 401


def test_ml_predict_requires_authentication(client):
    headers = get_csrf_headers(client)

    response = client.post(
        "/api/ml/predict",
        json={"features": {}},
        headers=headers
    )

    assert response.status_code == 401


def test_ml_predict_rejects_missing_features_for_authenticated_user(app):
    email = f"ml-test-{uuid4().hex}@example.com"

    try:
        with app.app_context():
            user_id = create_test_user(email)

        with app.test_client() as test_client:
            headers = get_csrf_headers(test_client)

            with test_client.session_transaction() as sess:
                sess["user_id"] = user_id

            response = test_client.post(
                "/api/ml/predict",
                json={"features": {}},
                headers=headers
            )

            assert response.status_code == 400
            data = response.get_json()
            assert data is not None
            assert "missing_features" in data
            assert len(data["missing_features"]) == 6

    finally:
        with app.app_context():
            cleanup_test_user(email)


def test_ml_predict_returns_valid_cluster_for_authenticated_user(app):
    email = f"ml-predict-{uuid4().hex}@example.com"

    try:
        with app.app_context():
            user_id = create_test_user(email)

        with app.test_client() as test_client:
            headers = get_csrf_headers(test_client)

            with test_client.session_transaction() as sess:
                sess["user_id"] = user_id

            response = test_client.post(
                "/api/ml/predict",
                json={
                    "features": {
                        "facility_count": 2,
                        "utilization_ratio": 0.5,
                        "overdue_ratio": 0.2,
                        "posted_payment_ratio": 0.6,
                        "pending_payment_ratio": 0.2,
                        "reversed_payment_ratio": 0.2
                    }
                },
                headers=headers
            )

            assert response.status_code == 200, response.get_data(as_text=True)

            data = response.get_json()
            assert data["status"] == "success"
            assert data["algorithm"] == "K-Means"
            assert 0 <= data["cluster_id"] < 6
            assert data["risk_cohort"]
            assert "not probability of default" in data["warning"]

    finally:
        with app.app_context():
            cleanup_test_user(email)
