from datetime import date
from uuid import UUID

from flask import Blueprint, jsonify, request

from permissions import require_permission, require_portfolio_access

from liquidity.liquidity_service import (
    get_repayment_inflows,
    get_facility_maturity_ladder,
)


liquidity_bp = Blueprint(
    "liquidity",
    __name__,
    url_prefix="/api/liquidity"
)


def error_response(message, status_code):
    return jsonify({
        "status": "error",
        "message": message
    }), status_code


def parse_date(value, field_name, required=False):
    if not value:
        if required:
            return None, error_response(
                f"{field_name} is required. Use YYYY-MM-DD.",
                400
            )
        return None, None

    try:
        return date.fromisoformat(value), None
    except ValueError:
        return None, error_response(
            f"Invalid {field_name}. Use YYYY-MM-DD.",
            400
        )


def serialize_value(value):
    if isinstance(value, UUID):
        return str(value)

    if isinstance(value, date):
        return value.isoformat()

    if hasattr(value, "as_tuple"):
        return float(value)

    if isinstance(value, dict):
        return {
            key: serialize_value(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [serialize_value(item) for item in value]

    return value


@liquidity_bp.get("/repayment-inflows/<uuid:portfolio_id>")
@require_permission("view_exposure")
@require_portfolio_access
def repayment_inflows(portfolio_id):
    start_date, error = parse_date(
        request.args.get("start_date"),
        "start_date",
        required=True
    )
    if error:
        return error

    end_date, error = parse_date(
        request.args.get("end_date"),
        "end_date",
        required=True
    )
    if error:
        return error

    if start_date > end_date:
        return error_response(
            "start_date cannot be later than end_date.",
            400
        )

    result = get_repayment_inflows(
        portfolio_id=portfolio_id,
        start_date=start_date,
        end_date=end_date
    )

    return jsonify({
        "status": "success",
        "portfolio_id": str(portfolio_id),
        "data": serialize_value(result),
        "currency_note": "Inflows are reported separately by currency. Only POSTED repayments are included."
    }), 200


@liquidity_bp.get("/maturity-ladder/<uuid:portfolio_id>")
@require_permission("view_exposure")
@require_portfolio_access
def maturity_ladder(portfolio_id):
    as_of_date, error = parse_date(
        request.args.get("as_of_date"),
        "as_of_date"
    )
    if error:
        return error

    result = get_facility_maturity_ladder(
        portfolio_id=portfolio_id,
        as_of_date=as_of_date
    ) if as_of_date else get_facility_maturity_ladder(
        portfolio_id=portfolio_id
    )

    return jsonify({
        "status": "success",
        "portfolio_id": str(portfolio_id),
        "data": serialize_value(result),
        "currency_note": "Outstanding and overdue amounts are reported separately by currency. This maturity ladder is not a cash-flow or regulatory liquidity ratio calculation."
    }), 200
