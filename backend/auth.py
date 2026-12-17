from flask import Blueprint, request, jsonify, session
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from flask_wtf.csrf import generate_csrf

from extensions import db
from models import User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

@auth_bp.route("/csrf", methods=["GET"])
def get_csrf_token():
    return jsonify({
        "csrf_token": generate_csrf()
    }), 200


@auth_bp.route("/register", methods=["POST"])
def register():

    data = request.get_json(silent=True) or {}

    full_name = data.get("full_name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not full_name or not email or not password:
        return jsonify({
            "error": "Full name, email and password are required"
        }), 400

    if len(full_name) > 120 or len(email) > 255:
        return jsonify({"error": "Input is too long"}), 400

    if len(password) < 12:
        return jsonify({
            "error": "Password must contain at least 12 characters"
        }), 400

    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({"error": "Enter a valid email address"}), 400

    existing_user = User.query.filter_by(email=email).first()

    if existing_user:
        return jsonify({"error": "Email already registered"}), 409

    junior_role = db.session.execute(
        text("SELECT role_id FROM roles WHERE role_name = :name"),
        {"name": "Junior Analyst"}
    ).scalar_one_or_none()

    if junior_role is None:
        return jsonify({
            "error": "Default user role is not configured"
        }), 500

    try:
        user = User(full_name=full_name, email=email)
        user.set_password(password)

        db.session.add(user)
        db.session.flush()

        db.session.execute(
            text("""
                INSERT INTO user_roles (user_id, role_id)
                VALUES (:user_id, :role_id)
            """),
            {
                "user_id": user.user_id,
                "role_id": junior_role
            }
        )

        db.session.commit()

        return jsonify({
            "message": "Registration successful",
            "user": {
                "id": str(user.user_id),
                "full_name": user.full_name,
                "email": user.email,
                "role": "Junior Analyst"
            }
        }), 201

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Email already registered"}), 409

    except Exception:
        db.session.rollback()
        raise


@auth_bp.route("/login", methods=["POST"])
def login():

    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "error": "Email and password are required"
        }), 400

    user = User.query.filter_by(email=email).first()

    if user is None or not user.check_password(password):
        return jsonify({
            "error": "Invalid email or password"
        }), 401

    if not user.is_active:
        return jsonify({"error": "Account is inactive"}), 403

    session.clear()
    session["user_id"] = str(user.user_id)
    session.permanent = True

    return jsonify({
        "message": "Login successful",
        "user": {
            "id": str(user.user_id),
            "full_name": user.full_name,
            "email": user.email
        }
    }), 200


@auth_bp.route("/logout", methods=["POST"])
def logout():

    if "user_id" not in session:
        return jsonify({"error": "Not logged in"}), 401

    session.clear()

    return jsonify({"message": "Logout successful"}), 200


@auth_bp.route("/me", methods=["GET"])
def current_user():

    user_id = session.get("user_id")

    if not user_id:
        return jsonify({"error": "Authentication required"}), 401

    user = db.session.get(User, user_id)

    if user is None or not user.is_active:
        session.clear()
        return jsonify({"error": "User not found or inactive"}), 401

    return jsonify({
        "user": {
            "id": str(user.user_id),
            "full_name": user.full_name,
            "email": user.email
        }
    }), 200