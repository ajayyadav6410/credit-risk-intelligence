import io
import secrets

import pyotp
import qrcode
import time
from extensions import limiter

from flask import Blueprint, request, jsonify, session, current_app
from sqlalchemy import select
from datetime import datetime, timezone
from extensions import db
from models import User
from security_utils import (
    encrypt_mfa_secret,
    decrypt_mfa_secret,
    generate_totp_secret,
    verify_totp,
    get_totp_counter,
    generate_recovery_codes,
    hash_recovery_codes,
    consume_recovery_code,
)

mfa_bp = Blueprint("mfa", __name__, url_prefix="/api/mfa")


def authenticated_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    user = db.session.get(User, user_id)
    if user is None or not user.is_active:
        session.clear()
        return None
    return user


def pending_login_user():
    user_id = session.get("mfa_pending_user_id")
    pending_at = session.get("mfa_pending_at")

    if not user_id or not isinstance(pending_at, int):
        session.clear()
        return None

    if time.time() - pending_at > 300:
        session.clear()
        return None

    user = db.session.get(User, user_id)

    if user is None or not user.is_active or not user.mfa_enabled:
        session.clear()
        return None

    return user


@mfa_bp.route("/setup", methods=["POST"])
def setup_mfa():
    user = authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    if user.mfa_enabled:
        return jsonify({"error": "MFA is already enabled"}), 409

    secret = generate_totp_secret()
    user.mfa_pending_secret_encrypted = encrypt_mfa_secret(secret)
    user.mfa_pending_at = datetime.now(timezone.utc)
    
    db.session.commit()

    uri = pyotp.TOTP(secret).provisioning_uri(
        name=user.email,
        issuer_name="Credit Risk Intelligence Engine"
    )

    qr = qrcode.make(uri)
    buffer = io.BytesIO()
    qr.save(buffer, format="PNG")

    import base64
    qr_base64 = base64.b64encode(buffer.getvalue()).decode("ascii")

    return jsonify({
        "message": "MFA setup initiated",
        "secret": secret,
        "qr_code": f"data:image/png;base64,{qr_base64}"
    }), 200


@mfa_bp.route("/enable", methods=["POST"])
def enable_mfa():
    user = authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    data = request.get_json(silent=True) or {}
    token = data.get("token")

    if not isinstance(token, str):
        return jsonify({"error": "A valid TOTP token is required"}), 400

    if not user.mfa_pending_secret_encrypted:
        return jsonify({
            "error": "MFA setup not found. Please start again."
        }), 400

    pending_at = user.mfa_pending_at

    if pending_at is None:
        user.mfa_pending_secret_encrypted = None
        db.session.commit()
        return jsonify({
            "error": "MFA setup expired. Please start again."
        }), 400

    if pending_at.tzinfo is None:
        pending_at = pending_at.replace(tzinfo=timezone.utc)

    age_seconds = (
        datetime.now(timezone.utc) - pending_at
    ).total_seconds()

    if age_seconds < 0 or age_seconds > 600:
        user.mfa_pending_secret_encrypted = None
        user.mfa_pending_at = None
        db.session.commit()
        return jsonify({
            "error": "MFA setup expired. Please start again."
        }), 400

    secret = decrypt_mfa_secret(
        user.mfa_pending_secret_encrypted
    )

    counter = get_totp_counter(secret, token)

    if counter is None:
        return jsonify({
            "error": "Invalid authenticator code"
        }), 401

    recovery_codes = generate_recovery_codes()

    user.mfa_secret_encrypted = user.mfa_pending_secret_encrypted
    user.mfa_pending_secret_encrypted = None
    user.mfa_pending_at = None
    user.mfa_recovery_codes = hash_recovery_codes(recovery_codes)
    user.mfa_enabled = True
    user.mfa_last_totp_step = counter

    db.session.commit()

    return jsonify({
        "message": "MFA enabled successfully",
        "recovery_codes": recovery_codes
    }), 200

@mfa_bp.route("/verify", methods=["POST"])
@limiter.limit("5 per minute")
def verify_mfa_login():
    pending_user = pending_login_user()

    if pending_user is None:
        return jsonify({
            "error": "MFA login challenge not found"
        }), 401

    user_id = pending_user.user_id

    data = request.get_json(silent=True) or {}
    token = data.get("token")

    if not isinstance(token, str):
        return jsonify({
            "error": "Authenticator or recovery code is required"
        }), 400

    try:
        user = db.session.execute(
            select(User)
            .where(User.user_id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()

        if user is None or not user.is_active or not user.mfa_enabled:
            db.session.rollback()
            session.clear()
            return jsonify({"error": "Invalid MFA challenge"}), 401

        secret = decrypt_mfa_secret(user.mfa_secret_encrypted)
        counter = get_totp_counter(secret, token)

        if counter is not None:
            last_counter = user.mfa_last_totp_step

            if last_counter is not None and counter <= last_counter:
                db.session.rollback()
                return jsonify({
                    "error": "Authenticator code already used"
                }), 401

            user.mfa_last_totp_step = counter

        else:
            remaining = consume_recovery_code(
                token,
                user.mfa_recovery_codes or []
            )

            if remaining is None:
                db.session.rollback()
                return jsonify({"error": "Invalid MFA code"}), 401

            user.mfa_recovery_codes = remaining

        db.session.commit()

        session.clear()
        session["user_id"] = str(user.user_id)
        session.permanent = True

        return jsonify({
            "message": "MFA verification successful",
            "user": {
                "id": str(user.user_id),
                "full_name": user.full_name,
                "email": user.email
            }
        }), 200

    except Exception:
        db.session.rollback()
        current_app.logger.exception("MFA verification failed")
        return jsonify({
            "error": "MFA verification could not be completed"
        }), 500


@mfa_bp.route("/disable", methods=["POST"])
def disable_mfa():
    user = authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    data = request.get_json(silent=True) or {}
    token = data.get("token")

    if not isinstance(token, str):
        return jsonify({"error": "Authenticator code is required"}), 400

    secret = decrypt_mfa_secret(user.mfa_secret_encrypted)

    if not verify_totp(secret, token):
        return jsonify({"error": "Invalid authenticator code"}), 401

    user.mfa_enabled = False
    user.mfa_secret_encrypted = None
    user.mfa_pending_secret_encrypted = None
    user.mfa_recovery_codes = None

    db.session.commit()

    return jsonify({"message": "MFA disabled successfully"}), 200