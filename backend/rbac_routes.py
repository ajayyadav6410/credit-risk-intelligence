from flask import Blueprint, jsonify, session
from sqlalchemy import text

from extensions import db
from permissions import require_permission, require_portfolio_access


rbac_bp = Blueprint(
    "rbac",
    __name__,
    url_prefix="/api/secure"
)


# ---------------------------------------------------------
# 1. LIST ONLY ASSIGNED PORTFOLIOS
# ---------------------------------------------------------

@rbac_bp.get("/portfolio")
@require_permission("view_portfolio")
def secure_portfolio():

    user_id = session.get("user_id")

    query = text("""
        SELECT
            p.portfolio_id,
            p.portfolio_name,
            p.description,
            p.is_active
        FROM user_portfolios up
        JOIN portfolios p
            ON up.portfolio_id = p.portfolio_id
        WHERE up.user_id = :user_id
          AND p.is_active = TRUE
        ORDER BY p.portfolio_name
    """)

    results = db.session.execute(
        query,
        {"user_id": user_id}
    ).mappings().all()

    portfolios = [
        {
            "portfolio_id": str(row["portfolio_id"]),
            "portfolio_name": row["portfolio_name"],
            "description": row["description"],
            "is_active": row["is_active"]
        }
        for row in results
    ]

    return jsonify({
        "status": "success",
        "count": len(portfolios),
        "portfolios": portfolios
    }), 200


# ---------------------------------------------------------
# 2. ACCESS A SPECIFIC ASSIGNED PORTFOLIO
# ---------------------------------------------------------

@rbac_bp.get("/portfolio/<uuid:portfolio_id>")
@require_permission("view_portfolio")
@require_portfolio_access
def secure_portfolio_detail(portfolio_id):

    query = text("""
        SELECT
            portfolio_id,
            portfolio_name,
            description,
            is_active,
            created_at
        FROM portfolios
        WHERE portfolio_id = :portfolio_id
    """)

    portfolio = db.session.execute(
        query,
        {"portfolio_id": portfolio_id}
    ).mappings().one_or_none()

    if portfolio is None:
        return jsonify({
            "error": "Portfolio not found"
        }), 404

    return jsonify({
        "status": "success",
        "portfolio": {
            "portfolio_id": str(portfolio["portfolio_id"]),
            "portfolio_name": portfolio["portfolio_name"],
            "description": portfolio["description"],
            "is_active": portfolio["is_active"],
            "created_at": portfolio["created_at"].isoformat()
        }
    }), 200


# ---------------------------------------------------------
# 3. USER MANAGEMENT
# ---------------------------------------------------------

@rbac_bp.get("/users")
@require_permission("manage_users")
def secure_user_management():

    return jsonify({
        "status": "success",
        "message": "User management access granted",
        "required_permission": "manage_users"
    }), 200