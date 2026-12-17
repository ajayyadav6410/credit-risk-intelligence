from datetime import date
from uuid import UUID

from flask import Blueprint, jsonify, request, session
from sqlalchemy import text

from extensions import db
from permissions import require_permission, require_portfolio_access

from analytics.exposure_service import get_exposure_summary
from analytics.portfolio_service import get_portfolio_exposure
from analytics.counterparty_service import get_counterparty_exposure
from analytics.concentration_service import get_sector_concentration


analytics_bp = Blueprint(
    "analytics",
    __name__,
    url_prefix="/api/analytics"
)


def error_response(message, status_code):
    return jsonify({
        "status": "error",
        "message": message
    }), status_code


def get_report_date():
    value = request.args.get("as_of_date")

    if not value:
        return None

    try:
        return date.fromisoformat(value)
    except ValueError:
        return False


def get_authorized_portfolio_id():
    value = request.args.get("portfolio_id")

    if not value:
        return None, error_response(
            "portfolio_id is required for portfolio-scoped analytics.",
            400
        )

    try:
        portfolio_id = UUID(value)
    except (ValueError, TypeError):
        return None, error_response("Invalid portfolio_id.", 400)

    user_id = session.get("user_id")

    allowed = db.session.execute(
        text("""
            SELECT 1
            FROM user_portfolios up
            JOIN portfolios p
              ON p.portfolio_id = up.portfolio_id
            WHERE up.user_id = :user_id
              AND up.portfolio_id = :portfolio_id
              AND p.is_active = TRUE
            LIMIT 1
        """),
        {
            "user_id": user_id,
            "portfolio_id": portfolio_id
        }
    ).scalar_one_or_none()

    if allowed is None:
        return None, error_response("Portfolio access denied.", 403)

    return portfolio_id, None


def serialize_rows(rows):
    result = []

    for row in rows:
        item = {}

        for key, value in row.items():
            if isinstance(value, UUID):
                item[key] = str(value)
            elif hasattr(value, "isoformat"):
                item[key] = value.isoformat()
            elif hasattr(value, "as_tuple"):
                item[key] = float(value)
            else:
                item[key] = value

        result.append(item)

    return result


@analytics_bp.get("/exposure")
@require_permission("view_exposure")
def exposure_summary():
    portfolio_id, error = get_authorized_portfolio_id()
    if error:
        return error

    report_date = get_report_date()
    if report_date is False:
        return error_response("Invalid date. Use YYYY-MM-DD.", 400)

    rows = get_exposure_summary(
        as_of_date=report_date,
        portfolio_id=portfolio_id
    )

    return jsonify({
        "status": "success",
        "report_date": report_date.isoformat() if report_date else None,
        "currency_note": "Amounts are reported separately by currency.",
        "portfolio_id": str(portfolio_id),
        "data": serialize_rows(rows)
    }), 200


@analytics_bp.get("/portfolio/<uuid:portfolio_id>")
@require_permission("view_exposure")
@require_portfolio_access
def portfolio_analytics(portfolio_id):
    report_date = get_report_date()
    if report_date is False:
        return error_response("Invalid date. Use YYYY-MM-DD.", 400)

    rows = get_portfolio_exposure(report_date, portfolio_id)

    return jsonify({
        "status": "success",
        "portfolio_id": str(portfolio_id),
        "data": serialize_rows(rows)
    }), 200


@analytics_bp.get("/counterparties")
@require_permission("view_exposure")
def counterparty_analytics():
    portfolio_id, error = get_authorized_portfolio_id()
    if error:
        return error

    report_date = get_report_date()
    if report_date is False:
        return error_response("Invalid date. Use YYYY-MM-DD.", 400)

    rows = get_counterparty_exposure(report_date, portfolio_id)

    return jsonify({
        "status": "success",
        "portfolio_id": str(portfolio_id),
        "data": serialize_rows(rows)
    }), 200


@analytics_bp.get("/sectors")
@require_permission("view_exposure")
def sector_analytics():
    portfolio_id, error = get_authorized_portfolio_id()
    if error:
        return error

    report_date = get_report_date()
    if report_date is False:
        return error_response("Invalid date. Use YYYY-MM-DD.", 400)

    rows = get_sector_concentration(report_date, portfolio_id)

    return jsonify({
        "status": "success",
        "portfolio_id": str(portfolio_id),
        "data": serialize_rows(rows)
    }), 200