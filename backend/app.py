import os
from flask import Flask, jsonify, request
from sqlalchemy import text
from mfa_routes import mfa_bp

from config import Config
from extensions import db, migrate, csrf, limiter
from auth import auth_bp
from rbac_routes import rbac_bp
from analytics_routes import analytics_bp
from liquidity.liquidity_routes import liquidity_bp

from password_reset import password_reset_bp
from redis import Redis
from redis.exceptions import RedisError
from flask import request

# Load SQLAlchemy models for Flask-Migrate
import models


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    if not app.config.get("SECRET_KEY") or len(app.config["SECRET_KEY"]) < 32:
        raise RuntimeError("SECRET_KEY must be set to a random value of at least 32 characters.")
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("DATABASE_URL is missing.")

    environment = os.getenv("FLASK_ENV", "production").strip().lower()
    if environment == "production" and os.getenv("COOKIE_SECURE", "true").lower() not in {"1", "true", "yes"}:
        raise RuntimeError("COOKIE_SECURE must be true in production.")
    if environment == "production" and not os.getenv("REDIS_URL"):
        raise RuntimeError("REDIS_URL is required in production for shared rate-limit storage.")

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    if environment == "production":
        rate_limit_storage = os.getenv("REDIS_URL")
    else:
        rate_limit_storage = "memory://"

    app.config["RATELIMIT_STORAGE_URI"] = rate_limit_storage
    limiter.storage_uri = rate_limit_storage
    limiter.init_app(app)

    redis_url = os.getenv("REDIS_URL")

    if environment == "production":

        if not redis_url:
            raise RuntimeError(
                "REDIS_URL is required in production"
            )

        try:

            redis_client = Redis.from_url(
                redis_url,
                socket_connect_timeout=3,
                socket_timeout=3
            )

            redis_client.ping()

        except RedisError as exc:

            raise RuntimeError(
                "Redis connection failed"
            ) from exc

    app.register_blueprint(auth_bp)
    app.register_blueprint(rbac_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(liquidity_bp)
    app.register_blueprint(mfa_bp)
    app.register_blueprint(password_reset_bp)

    @app.route("/")
    def home():
        return jsonify({
            "message": "Credit Risk Intelligence Engine",
            "status": "Application is running",
            "environment": environment,
        })

    debug_enabled = os.getenv(
        "FLASK_DEBUG", "false"
    ).strip().lower() in {"1", "true", "yes"}

    if environment == "production" and debug_enabled:
        raise RuntimeError("FLASK_DEBUG must be disabled in production.")


    @app.route("/health/db")
    def database_health():
        try:
            result = db.session.execute(text("SELECT current_database()")).scalar()
            return jsonify({"database": result, "status": "connected"}), 200
        except Exception:
            app.logger.exception("Database connection failed")
            return jsonify({"status": "database connection failed"}), 503


    @app.after_request
        
    def add_security_headers(response):

        response.headers["X-Content-Type-Options"] = "nosniff"

        response.headers["X-Frame-Options"] = "DENY"

        response.headers["Referrer-Policy"] = (
            "strict-origin-when-cross-origin"
        )

        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )

        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'"
        )

        if environment == "production":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )

        if request.path.startswith("/api/auth/"):
            response.headers["Cache-Control"] = "no-store"

        return response

    @app.route("/health/security")
    def security_health():

        redis_url = os.getenv("REDIS_URL")

        if not redis_url:
            return jsonify({
                "redis": "not configured",
                "status": "unavailable"
            }), 503

        try:

            Redis.from_url(
                redis_url,
                socket_connect_timeout=3,
                socket_timeout=3
            ).ping()

            return jsonify({
                "redis": "connected",
                "rate_limit_storage": "redis",
                "status": "ok"
            }), 200

        except RedisError:

            app.logger.exception(
                "Redis health check failed"
            )

            return jsonify({
                "redis": "disconnected",
                "status": "unavailable"
            }), 503
    

    from ml_api import ml_bp
    app.register_blueprint(ml_bp)
    return app




if __name__ == "__main__":
    application = create_app()
    debug = os.getenv("FLASK_DEBUG", "false").strip().lower() in {"1", "true", "yes"}
    application.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=debug)

