import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    ENV = os.getenv("FLASK_ENV", "development").lower()
    DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.getenv("COOKIE_SECURE", "false").lower() == "true"
    )

    PERMANENT_SESSION_LIFETIME = 1800

    WTF_CSRF_ENABLED = True
    WTF_CSRF_CHECK_DEFAULT = True
    WTF_CSRF_HEADERS = ["X-CSRFToken", "X-CSRF-Token"]

    RATELIMIT_STORAGE_URI = os.getenv(
        "REDIS_URL", "memory://"
    )
    RATELIMIT_HEADERS_ENABLED = True

        # SMTP Email Configuration

    SMTP_HOST = os.getenv("SMTP_HOST")

    SMTP_PORT = int(
        os.getenv("SMTP_PORT", "587")
    )

    SMTP_USERNAME = os.getenv("SMTP_USERNAME")

    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")

    SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL")

    FRONTEND_BASE_URL = os.getenv(
        "FRONTEND_BASE_URL", ""
    )