"""Test database configuration.

This module provides a TestSettings class that overrides DB_NAME to point
to the isolated test database (empireae_crm_test). It is used exclusively
by automated tests and must never be used by the production application.

Safety: This module enforces that the database name is empireae_crm_test.
If any other database name is configured, importing this module will raise
an error to prevent accidental tests against the development database.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


# Locate the .env file in the project root
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class TestSettings(BaseSettings):
    """Test settings that override DB_NAME to empireae_crm_test."""

    # Application settings
    APP_NAME: str = "Empireae CRM Test"

    # PostgreSQL settings
    DB_USERNAME: str = "postgres"
    DB_PASSWORD: str = "Password@123"
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 5432
    DB_NAME: str = "empireae_crm_test"

    # JWT authentication settings
    JWT_SECRET_KEY: str = "test-jwt-secret-key-do-not-use-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # MFA settings
    MFA_ENCRYPTION_KEY: str = "ldEMSZNjMZ-yDzUfyQc5gFSsSxYZvDFkqNVjWOHhKGQ="
    MFA_ISSUER_NAME: str = "Empireae CRM Test"

    # Failed login / lockout settings
    MAX_FAILED_LOGIN_ATTEMPTS: int = 5
    LOCKOUT_DURATION_MINUTES: int = 30

    # CSRF settings
    CSRF_SECRET_KEY: str = "test-csrf-secret-key-do-not-use-in-production-32chars"
    CSRF_COOKIE_NAME: str = "csrf_token"
    CSRF_HEADER_NAME: str = "X-CSRF-Token"

    # Session cookie settings
    SESSION_COOKIE_NAME: str = "session_id"
    SESSION_COOKIE_SECURE: bool = False
    SESSION_COOKIE_SAMESITE: str = "lax"

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def DATABASE_URL(self):
        return URL.create(
            drivername="postgresql+psycopg2",
            username=self.DB_USERNAME,
            password=self.DB_PASSWORD,
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME,
        )


# Safety check: enforce test database name at import time
test_settings = TestSettings()
if test_settings.DB_NAME != "empireae_crm_test":
    raise RuntimeError(
        f"Test database misconfigured: DB_NAME={test_settings.DB_NAME}. "
        "Expected empireae_crm_test. Tests must not run against the development database."
    )
