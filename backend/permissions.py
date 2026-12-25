from functools import wraps

from flask import session, jsonify
from sqlalchemy import text

from extensions import db


def require_permission(permission_name):
    """
    Checks whether the logged-in user has
    the required permission in PostgreSQL.
    """

    def decorator(view_function):

        @wraps(view_function)
        def wrapper(*args, **kwargs):

            user_id = session.get("user_id")

            # Check login
            if not user_id:
                return jsonify({
                    "error": "Authentication required"
                }), 401

            # Check permission
            query = text("""
                SELECT 1
                FROM users u
                JOIN user_roles ur
                    ON u.user_id = ur.user_id
                JOIN role_permissions rp
                    ON ur.role_id = rp.role_id
                JOIN permissions p
                    ON rp.permission_id = p.permission_id
                WHERE u.user_id = :user_id
                  AND u.is_active = TRUE
                  AND p.permission_name = :permission_name
                LIMIT 1
            """)

            result = db.session.execute(
                query,
                {
                    "user_id": user_id,
                    "permission_name": permission_name
                }
            ).scalar_one_or_none()

            if result is None:
                return jsonify({
                    "error": "Permission denied"
                }), 403

            return view_function(*args, **kwargs)

        return wrapper

    return decorator


def require_portfolio_access(view_function):
    """
    Allows access only when the logged-in user
    is assigned to the requested active portfolio.
    """

    @wraps(view_function)
    def wrapper(*args, **kwargs):

        user_id = session.get("user_id")
        portfolio_id = kwargs.get("portfolio_id")

        if not user_id:
            return jsonify({
                "error": "Authentication required"
            }), 401

        if portfolio_id is None:
            return jsonify({
                "error": "Portfolio ID is required"
            }), 400

        query = text("""
    SELECT 1
    FROM users u
    JOIN user_portfolios up
        ON u.user_id = up.user_id
    JOIN portfolios p
        ON up.portfolio_id = p.portfolio_id
    WHERE u.user_id = :user_id
      AND u.is_active = TRUE
      AND up.portfolio_id = :portfolio_id
      AND p.is_active = TRUE
    LIMIT 1
            """)

        result = db.session.execute(
            query,
            {
                "user_id": user_id,
                "portfolio_id": portfolio_id
            }
        ).scalar_one_or_none()

        if result is None:
            return jsonify({
                "error": "Access denied: Portfolio not assigned to this user"
            }), 403

        return view_function(*args, **kwargs)

    return wrapper