
import pytest
from uuid import uuid4
from sqlalchemy import text

from app import create_app
from extensions import db


@pytest.fixture
def app():
    application = create_app()
    application.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
    )
    return application


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def test_data(app):
    """
    Creates temporary users and portfolios for RBAC tests.
    Keeps Flask application context active during setup,
    test execution, and cleanup.
    """
    created_users = []
    created_portfolios = []

    with app.app_context():

        def create_user(role_name, is_active=True):
            user_id = str(uuid4())
            email = f"rbac-{uuid4().hex}@example.com"

            with db.engine.begin() as connection:
                role_id = connection.execute(
                    text("""
                        SELECT role_id
                        FROM roles
                        WHERE role_name = :role_name
                    """),
                    {"role_name": role_name},
                ).scalar_one()

                connection.execute(
                    text("""
                        INSERT INTO users (
                            user_id,
                            full_name,
                            email,
                            password_hash,
                            is_active,
                            created_at,
                            updated_at
                        )
                        VALUES (
                            :user_id,
                            :full_name,
                            :email,
                            :password_hash,
                            :is_active,
                            NOW(),
                            NOW()
                        )
                    """),
                    {
                        "user_id": user_id,
                        "full_name": "RBAC Test User",
                        "email": email,
                        "password_hash": "test-only-password-hash",
                        "is_active": is_active,
                    },
                )

                connection.execute(
                    text("""
                        INSERT INTO user_roles (user_id, role_id)
                        VALUES (:user_id, :role_id)
                    """),
                    {
                        "user_id": user_id,
                        "role_id": role_id,
                    },
                )

            created_users.append(user_id)
            return user_id

        def create_portfolio(name=None, is_active=True):
            portfolio_id = str(uuid4())

            with db.engine.begin() as connection:
                connection.execute(
                    text("""
                        INSERT INTO portfolios (
                            portfolio_id,
                            portfolio_name,
                            description,
                            is_active,
                            created_at
                        )
                        VALUES (
                            :portfolio_id,
                            :portfolio_name,
                            :description,
                            :is_active,
                            NOW()
                        )
                    """),
                    {
                        "portfolio_id": portfolio_id,
                        "portfolio_name": (
                            name or f"RBAC Test {uuid4().hex[:8]}"
                        ),
                        "description": "Temporary RBAC test portfolio",
                        "is_active": is_active,
                    },
                )

            created_portfolios.append(portfolio_id)
            return portfolio_id

        def assign_portfolio(user_id, portfolio_id):
            with db.engine.begin() as connection:
                connection.execute(
                    text("""
                        INSERT INTO user_portfolios (
                            user_id,
                            portfolio_id,
                            assigned_at
                        )
                        VALUES (
                            :user_id,
                            :portfolio_id,
                            NOW()
                        )
                    """),
                    {
                        "user_id": user_id,
                        "portfolio_id": portfolio_id,
                    },
                )

        try:
            yield {
                "create_user": create_user,
                "create_portfolio": create_portfolio,
                "assign_portfolio": assign_portfolio,
            }

        finally:
            with db.engine.begin() as connection:

                for portfolio_id in created_portfolios:
                    connection.execute(
                        text("""
                            DELETE FROM user_portfolios
                            WHERE portfolio_id = :portfolio_id
                        """),
                        {"portfolio_id": portfolio_id},
                    )

                for user_id in created_users:
                    connection.execute(
                        text("""
                            DELETE FROM user_roles
                            WHERE user_id = :user_id
                        """),
                        {"user_id": user_id},
                    )

                    connection.execute(
                        text("""
                            DELETE FROM users
                            WHERE user_id = :user_id
                        """),
                        {"user_id": user_id},
                    )

                for portfolio_id in created_portfolios:
                    connection.execute(
                        text("""
                            DELETE FROM portfolios
                            WHERE portfolio_id = :portfolio_id
                        """),
                        {"portfolio_id": portfolio_id},
                    )


def login_as(client, user_id):
    with client.session_transaction() as session:
        session["user_id"] = str(user_id)
        session["_permanent"] = True


def test_junior_analyst_cannot_access_user_management(
    client, test_data
):
    user_id = test_data["create_user"]("Junior Analyst")
    login_as(client, user_id)

    response = client.get("/api/secure/users")

    assert response.status_code == 403


def test_admin_can_access_user_management(client, test_data):
    user_id = test_data["create_user"]("Admin")
    login_as(client, user_id)

    response = client.get("/api/secure/users")

    assert response.status_code == 200


def test_user_with_view_permission_can_access_assigned_portfolio(
    client, test_data
):
    user_id = test_data["create_user"]("Junior Analyst")
    portfolio_id = test_data["create_portfolio"]()

    test_data["assign_portfolio"](user_id, portfolio_id)
    login_as(client, user_id)

    response = client.get(
        f"/api/secure/portfolio/{portfolio_id}"
    )

    assert response.status_code == 200


def test_user_cannot_access_unassigned_portfolio(client, test_data):
    user_id = test_data["create_user"]("Junior Analyst")
    portfolio_id = test_data["create_portfolio"]()

    login_as(client, user_id)

    response = client.get(
        f"/api/secure/portfolio/{portfolio_id}"
    )

    assert response.status_code in (403, 404)


def test_inactive_user_cannot_access_portfolio_detail(
    client, test_data
):
    user_id = test_data["create_user"](
        "Admin",
        is_active=False,
    )
    portfolio_id = test_data["create_portfolio"]()

    test_data["assign_portfolio"](user_id, portfolio_id)
    login_as(client, user_id)

    response = client.get(
        f"/api/secure/portfolio/{portfolio_id}"
    )

    assert response.status_code in (401, 403)


def test_inactive_portfolio_cannot_be_accessed(client, test_data):
    user_id = test_data["create_user"]("Admin")
    portfolio_id = test_data["create_portfolio"](
        is_active=False
    )

    test_data["assign_portfolio"](user_id, portfolio_id)
    login_as(client, user_id)

    response = client.get(
        f"/api/secure/portfolio/{portfolio_id}"
    )

    assert response.status_code in (403, 404)
