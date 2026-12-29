from flask import current_app, request
from extensions import db
from models import QueryAuditLog


def audit_auth_event(
    action,
    status,
    user_id=None,
    details=None
):
    """
    Record authentication events.

    Never store passwords, reset tokens,
    MFA codes, or other credentials.
    """

    try:
        log = QueryAuditLog(
            user_id=user_id,
            action=action,
            resource_type="AUTH",
            status=status,
            ip_address=(request.remote_addr or "")[:45],
            details=details or {},
            request_id=(
                request.headers.get("X-Request-ID") or ""
            )[:100]
        )

        db.session.add(log)
        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Authentication audit logging failed"
        )