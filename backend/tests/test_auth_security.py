
import pytest
from uuid import uuid4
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
    test_client = app.test_client()
    test_client.environ_base["REMOTE_ADDR"] = f"test-{uuid4().hex}"
    return test_client


def get_csrf_token(client):
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return response.get_json()["csrf_token"]


# --------------------------------------------------
# AUTHENTICATION: BASIC AND NEGATIVE TESTS
# --------------------------------------------------

def test_login_requires_json_fields(client):
    token = get_csrf_token(client)

    response = client.post(
        "/api/auth/login",
        json={},
        headers={"X-CSRFToken": token},
    )

    assert response.status_code == 400
    assert "Email and password are required" in response.get_json()["error"]


def test_login_rejects_invalid_credentials(client):
    token = get_csrf_token(client)

    response = client.post(
        "/api/auth/login",
        json={
            "email": "nonexistent-security-test@example.com",
            "password": "WrongPassword123!"
        },
        headers={"X-CSRFToken": token},
    )

    assert response.status_code == 401


def test_logout_requires_authentication(client):
    token = get_csrf_token(client)

    response = client.post(
        "/api/auth/logout",
        headers={"X-CSRFToken": token},
    )

    assert response.status_code == 401


def test_logout_clears_session(client):
    token = get_csrf_token(client)

    with client.session_transaction() as session:
        session["user_id"] = "3ba60340-83c5-46dd-a341-b0cf5437ae81"

    response = client.post(
        "/api/auth/logout",
        headers={"X-CSRFToken": token},
    )

    assert response.status_code == 200
    assert response.get_json()["message"] == "Logout successful"

    with client.session_transaction() as session:
        assert "user_id" not in session


def test_current_user_requires_authentication(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401


# --------------------------------------------------
# CSRF SECURITY TESTS
# --------------------------------------------------

def test_csrf_rejects_post_without_token(client):
    response = client.post(
        "/api/auth/login",
        json={}
    )

    assert response.status_code == 400


def test_csrf_rejects_invalid_token(client):
    response = client.post(
        "/api/auth/login",
        json={},
        headers={"X-CSRFToken": "invalid-token"},
    )

    assert response.status_code == 400


def test_csrf_accepts_valid_token(client):
    token = get_csrf_token(client)

    response = client.post(
        "/api/auth/login",
        json={},
        headers={"X-CSRFToken": token},
    )

    # CSRF passes; route rejects the empty credentials.
    assert response.status_code == 400
    assert "Email and password are required" in response.get_json()["error"]


# --------------------------------------------------
# RBAC: UNAUTHENTICATED ACCESS
# --------------------------------------------------

def test_secure_portfolio_requires_authentication(client):
    response = client.get("/api/secure/portfolio")

    assert response.status_code == 401


def test_secure_users_requires_authentication(client):
    response = client.get("/api/secure/users")

    assert response.status_code == 401


# --------------------------------------------------
# INPUT VALIDATION
# --------------------------------------------------

@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"full_name": "Test User"},
        {"email": "test@example.com"},
        {"full_name": "", "email": "", "password": ""},
        {
            "full_name": "Test User",
            "email": "invalid-email",
            "password": "LongPassword123!"
        },
        {
            "full_name": "Test User",
            "email": "test@example.com",
            "password": "short"
        },
    ],
)
def test_registration_rejects_invalid_input(client, payload):
    token = get_csrf_token(client)

    response = client.post(
        "/api/auth/register",
        json=payload,
        headers={"X-CSRFToken": token},
    )

    assert response.status_code == 400


def test_registration_rejects_non_json_request(client):
    token = get_csrf_token(client)

    response = client.post(
        "/api/auth/register",
        data="not-json",
        content_type="text/plain",
        headers={"X-CSRFToken": token},
    )

    assert response.status_code == 400


# --------------------------------------------------
# RATE LIMITING
# --------------------------------------------------

def test_login_rate_limit(client):
    token = get_csrf_token(client)

    statuses = []

    for _ in range(6):
        response = client.post(
            "/api/auth/login",
            json={},
            headers={"X-CSRFToken": token},
        )
        statuses.append(response.status_code)

    assert statuses[:5] == [400, 400, 400, 400, 400]
    assert statuses[5] == 429


def test_registration_rate_limit(client):
    token = get_csrf_token(client)

    statuses = []

    for _ in range(4):
        response = client.post(
            "/api/auth/register",
            json={},
            headers={"X-CSRFToken": token},
        )
        statuses.append(response.status_code)

    assert statuses[:3] == [400, 400, 400]
    assert statuses[3] == 429




from uuid import uuid4

from sqlalchemy import text

from extensions import db
from models import User


def unique_email():
    return f"security-{uuid4().hex}@example.com"


def cleanup_test_user(email):
    with db.session.begin():
        user_id = db.session.execute(
            text("SELECT user_id FROM users WHERE email = :email"),
            {"email": email},
        ).scalar_one_or_none()

        if user_id:
            db.session.execute(
                text("DELETE FROM user_roles WHERE user_id = :user_id"),
                {"user_id": user_id},
            )
            db.session.execute(
                text("DELETE FROM users WHERE user_id = :user_id"),
                {"user_id": user_id},
            )


def test_successful_registration_assigns_junior_analyst(app):
    email = unique_email()
    password = "SecureTestPassword123!"

    try:
        with app.test_client() as client:
            token = get_csrf_token(client)

            response = client.post(
                "/api/auth/register",
                json={
                    "full_name": "Security Test User",
                    "email": email,
                    "password": password,
                },
                headers={"X-CSRFToken": token},
                environ_overrides={"REMOTE_ADDR": f"198.51.100.{uuid4().int % 254 + 1}"},
            )

            assert response.status_code == 201
            assert response.get_json()["user"]["role"] == "Junior Analyst"

        with app.app_context():
            user = User.query.filter_by(email=email).first()
            assert user is not None
            assert user.check_password(password)

            role_name = db.session.execute(
                text("""
                    SELECT r.role_name
                    FROM roles r
                    JOIN user_roles ur ON ur.role_id = r.role_id
                    WHERE ur.user_id = :user_id
                """),
                {"user_id": user.user_id},
            ).scalar_one()

            assert role_name == "Junior Analyst"

    finally:
        with app.app_context():
            cleanup_test_user(email)


def test_registration_rejects_duplicate_email(app):
    email = unique_email()
    password = "SecureTestPassword123!"

    try:
        with app.app_context():
            user = User(
                full_name="Existing Test User",
                email=email,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.commit()

        with app.test_client() as client:
            token = get_csrf_token(client)

            response = client.post(
                "/api/auth/register",
                json={
                    "full_name": "Duplicate Test User",
                    "email": email,
                    "password": password,
                },
                headers={"X-CSRFToken": token},
                environ_overrides={"REMOTE_ADDR": f"198.51.100.{uuid4().int % 254 + 1}"},
            )

            assert response.status_code == 409

    finally:
        with app.app_context():
            cleanup_test_user(email)


def test_successful_login_and_current_user(app):
    email = unique_email()
    password = "SecureTestPassword123!"

    try:
        with app.app_context():
            user = User(
                full_name="Login Test User",
                email=email,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.commit()

            expected_user_id = str(user.user_id)

        with app.test_client() as client:
            token = get_csrf_token(client)

            response = client.post(
                "/api/auth/login",
                json={
                    "email": email,
                    "password": password,
                },
                headers={"X-CSRFToken": token},
                environ_overrides={"REMOTE_ADDR": f"198.51.100.{uuid4().int % 254 + 1}"},
            )

            assert response.status_code == 200
            assert response.get_json()["user"]["id"] == expected_user_id

            me_response = client.get("/api/auth/me")
            assert me_response.status_code == 200
            assert me_response.get_json()["user"]["email"] == email

    finally:
        with app.app_context():
            cleanup_test_user(email)


def test_inactive_user_cannot_login(app):
    email = unique_email()
    password = "SecureTestPassword123!"

    try:
        with app.app_context():
            user = User(
                full_name="Inactive Test User",
                email=email,
                is_active=False,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.commit()

        with app.test_client() as client:
            token = get_csrf_token(client)

            response = client.post(
                "/api/auth/login",
                json={
                    "email": email,
                    "password": password,
                },
                headers={"X-CSRFToken": token},
                environ_overrides={"REMOTE_ADDR": f"198.51.100.{uuid4().int % 254 + 1}"},
            )

            assert response.status_code == 403
            assert response.get_json()["error"] == "Account is inactive"

    finally:
        with app.app_context():
            cleanup_test_user(email)
