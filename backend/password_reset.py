import hashlib
import secrets
import smtplib
import ssl

from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from urllib.parse import urlencode

from flask import (
    Blueprint,
    request,
    jsonify,
    current_app
)

from extensions import db, limiter
from models import User, PasswordResetToken
from auth_audit import audit_auth_event


password_reset_bp = Blueprint(
    "password_reset",
    __name__,
    url_prefix="/api/auth/password-reset"
)

TOKEN_EXPIRY_MINUTES = 30


def send_reset_email(recipient, reset_url):

    config = current_app.config

    host = config.get("SMTP_HOST")
    sender = config.get("SMTP_FROM_EMAIL")

    if not host or not sender:
        raise RuntimeError("SMTP configuration missing")

    message = EmailMessage()

    message["Subject"] = (
        "Password Reset - Credit Risk Intelligence Engine"
    )

    message["From"] = sender
    message["To"] = recipient

    message.set_content(
        f"""
A password reset was requested for your account.

Use this link within 30 minutes:

{reset_url}

If you did not request this, ignore this email.
"""
    )

    port = int(config.get("SMTP_PORT", 587))

    if port == 465:

        with smtplib.SMTP_SSL(
            host,
            port,
            context=ssl.create_default_context()
        ) as server:

            if config.get("SMTP_USERNAME"):
                server.login(
                    config["SMTP_USERNAME"],
                    config.get("SMTP_PASSWORD", "")
                )

            server.send_message(message)

    else:

        with smtplib.SMTP(host, port) as server:

            server.ehlo()

            server.starttls(
                context=ssl.create_default_context()
            )

            server.ehlo()

            if config.get("SMTP_USERNAME"):
                server.login(
                    config["SMTP_USERNAME"],
                    config.get("SMTP_PASSWORD", "")
                )

            server.send_message(message)


@password_reset_bp.route(
    "/request",
    methods=["POST"]
)
@limiter.limit("3 per hour")
def request_password_reset():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Valid JSON is required"
        }), 400

    email = data.get("email")

    if not isinstance(email, str):
        return jsonify({
            "error": "Valid email is required"
        }), 400

    email = email.strip().lower()

    if not email or len(email) > 255 or "@" not in email:
        return jsonify({
            "error": "Valid email is required"
        }), 400

    generic_response = {
        "message": (
            "If the account exists, "
            "password reset instructions will be emailed."
        )
    }

    user = User.query.filter_by(email=email).first()

    if user is None or not user.is_active:

        audit_auth_event(
            "PASSWORD_RESET_REQUEST",
            "SUCCESS"
        )

        return jsonify(generic_response), 200

    now = datetime.now(timezone.utc)

    raw_token = secrets.token_urlsafe(32)

    token_hash = hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()

    try:

        # Invalidate previous unused tokens.

        PasswordResetToken.query.filter_by(
            user_id=user.user_id,
            used_at=None
        ).update(
            {
                PasswordResetToken.used_at: now
            },
            synchronize_session=False
        )

        reset_record = PasswordResetToken(
            user_id=user.user_id,
            token_hash=token_hash,
            expires_at=(
                now + timedelta(
                    minutes=TOKEN_EXPIRY_MINUTES
                )
            )
        )

        db.session.add(reset_record)
        db.session.commit()

        frontend_url = (
            current_app.config.get(
                "FRONTEND_BASE_URL", ""
            ).rstrip("/")
        )

        if not frontend_url:
            raise RuntimeError(
                "FRONTEND_BASE_URL is missing"
            )

        reset_url = (
            frontend_url
            + "/reset-password?"
            + urlencode({"token": raw_token})
        )

        send_reset_email(
            user.email,
            reset_url
        )

        audit_auth_event(
            "PASSWORD_RESET_REQUEST",
            "SUCCESS",
            user.user_id
        )

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Password reset email delivery failed"
        )

        audit_auth_event(
            "PASSWORD_RESET_REQUEST",
            "FAILURE",
            user.user_id
        )

    return jsonify(generic_response), 200


@password_reset_bp.route(
    "/confirm",
    methods=["POST"]
)
@limiter.limit("5 per hour")
def confirm_password_reset():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Valid JSON is required"
        }), 400

    token = data.get("token")
    password = data.get("password")

    if (
        not isinstance(token, str)
        or not token
        or len(token) > 512
    ):
        return jsonify({
            "error": "Invalid or expired reset token"
        }), 400

    if (
        not isinstance(password, str)
        or not 12 <= len(password) <= 256
    ):
        return jsonify({
            "error": "Password must contain 12 to 256 characters"
        }), 400

    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    now = datetime.now(timezone.utc)

    try:

        reset_record = (
            PasswordResetToken.query
            .filter_by(
                token_hash=token_hash,
                used_at=None
            )
            .with_for_update()
            .first()
        )

        if (
            reset_record is None
            or reset_record.expires_at <= now
        ):

            db.session.rollback()

            audit_auth_event(
                "PASSWORD_RESET_CONFIRM",
                "FAILURE"
            )

            return jsonify({
                "error": "Invalid or expired reset token"
            }), 400

        user = db.session.get(
            User,
            reset_record.user_id
        )

        if user is None or not user.is_active:

            db.session.rollback()

            return jsonify({
                "error": "Invalid or expired reset token"
            }), 400

        user.set_password(password)

        reset_record.used_at = now

        # Invalidate any other unused reset tokens.

        PasswordResetToken.query.filter(
            PasswordResetToken.user_id == user.user_id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.reset_id != reset_record.reset_id
        ).update(
            {
                PasswordResetToken.used_at: now
            },
            synchronize_session=False
        )

        db.session.commit()

        audit_auth_event(
            "PASSWORD_RESET_CONFIRM",
            "SUCCESS",
            user.user_id
        )

        return jsonify({
            "message": (
                "Password reset successful. "
                "Please log in again."
            )
        }), 200

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Password reset confirmation failed"
        )

        audit_auth_event(
            "PASSWORD_RESET_CONFIRM",
            "FAILURE"
        )

        return jsonify({
            "error": "Password reset could not be completed"
        }), 500