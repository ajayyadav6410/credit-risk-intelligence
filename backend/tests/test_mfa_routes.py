import pytest
from app import create_app


@pytest.fixture()
def app():
    application = create_app()
    application.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=True,
    )
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


def csrf_headers(client):
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return {"X-CSRFToken": response.get_json()["csrf_token"]}


@pytest.mark.parametrize(
    "endpoint",
    [
        "/api/mfa/setup",
        "/api/mfa/enable",
        "/api/mfa/verify",
        "/api/mfa/disable",
    ],
)
def test_mfa_endpoints_require_authentication(client, endpoint):
    response = client.post(
        endpoint,
        json={"token": "123456"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 401
