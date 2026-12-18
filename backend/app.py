from flask import Flask, jsonify
from sqlalchemy import text

from config import Config
from extensions import db, migrate, csrf

from auth import auth_bp
from rbac_routes import rbac_bp
from analytics_routes import analytics_bp
from liquidity.liquidity_routes import liquidity_bp

# Load SQLAlchemy models for Flask-Migrate
import models


def create_app():

    app = Flask(__name__)

    app.config.from_object(Config)

    # Validate environment configuration
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is missing in .env")

    if not app.config["SQLALCHEMY_DATABASE_URI"]:
        raise RuntimeError("DATABASE_URL is missing in .env")

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    # Session cookie configuration
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = False  # Local HTTP only

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(rbac_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(liquidity_bp)
    @app.route("/")
    def home():

        return jsonify({
            "message": "Credit Risk Intelligence Engine",
            "status": "Application is running"
        })

    @app.route("/health/db")
    def database_health():

        try:
            result = db.session.execute(
                text("SELECT current_database()")
            ).scalar()

            return jsonify({
                "database": result,
                "status": "connected"
            }), 200

        except Exception:
            app.logger.exception("Database connection failed")

            return jsonify({
                "status": "database connection failed"
            }), 503

    return app


if __name__ == "__main__":

    app = create_app()
    app.run(debug=True)