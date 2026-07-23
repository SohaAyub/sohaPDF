"""
Application configuration — all secrets come from environment variables / .env file.
"""
import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()


class Config:
    # ------------------------------------------------------------------ #
    # Flask core
    # ------------------------------------------------------------------ #
    SECRET_KEY: str = os.environ.get("FLASK_SECRET_KEY", "change-me-in-production")
    FLASK_ENV: str = os.environ.get("FLASK_ENV", "production")
    DEBUG: bool = FLASK_ENV == "development"

    # ------------------------------------------------------------------ #
    # Database
    # ------------------------------------------------------------------ #
    SQLALCHEMY_DATABASE_URI: str = os.environ.get("DATABASE_URL", "")
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    # Neon requires SSL; SQLAlchemy passes connect_args through to psycopg2
    SQLALCHEMY_ENGINE_OPTIONS: dict = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    # ------------------------------------------------------------------ #
    # JWT
    # ------------------------------------------------------------------ #
    JWT_SECRET_KEY: str = os.environ.get("JWT_SECRET_KEY", "change-me-in-production")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=30)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)
    # Store tokens in httpOnly cookies for browser clients
    JWT_TOKEN_LOCATION: list = ["cookies"]
    JWT_COOKIE_SECURE: bool = FLASK_ENV != "development"   # HTTPS only in prod
    JWT_COOKIE_CSRF_PROTECT: bool = True
    JWT_ACCESS_COOKIE_NAME: str = "access_token_cookie"
    JWT_REFRESH_COOKIE_NAME: str = "refresh_token_cookie"

    # ------------------------------------------------------------------ #
    # File upload / conversion
    # ------------------------------------------------------------------ #
    MAX_UPLOAD_SIZE_MB: int = int(os.environ.get("MAX_UPLOAD_SIZE_MB", 15))
    MAX_CONTENT_LENGTH: int = MAX_UPLOAD_SIZE_MB * 1024 * 1024  # Flask uses bytes
    UPLOAD_FOLDER: str = os.path.abspath(
        os.environ.get("UPLOAD_FOLDER", "uploads")
    )
    CONVERTED_FOLDER: str = os.path.abspath(
        os.environ.get("CONVERTED_FOLDER", "converted")
    )
    ALLOWED_EXTENSIONS: set = {"doc", "docx"}
    FILE_RETENTION_MINUTES: int = int(os.environ.get("FILE_RETENTION_MINUTES", 60))

    # ------------------------------------------------------------------ #
    # WTForms / CSRF
    # ------------------------------------------------------------------ #
    WTF_CSRF_ENABLED: bool = True
    WTF_CSRF_TIME_LIMIT: int = 3600  # 1 hour


class TestingConfig(Config):
    TESTING: bool = True
    DEBUG: bool = True
    SQLALCHEMY_DATABASE_URI: str = "sqlite:///:memory:"
    WTF_CSRF_ENABLED: bool = False
    JWT_COOKIE_SECURE: bool = False
    JWT_COOKIE_CSRF_PROTECT: bool = False
    UPLOAD_FOLDER: str = "/tmp/doctopdf_test_uploads"
    CONVERTED_FOLDER: str = "/tmp/doctopdf_test_converted"


config_map = {
    "development": Config,
    "production": Config,
    "testing": TestingConfig,
}
