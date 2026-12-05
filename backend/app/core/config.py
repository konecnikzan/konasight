"""Environment-based application configuration."""

from enum import StrEnum
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Environment = Environment.DEVELOPMENT
    log_level: str = "INFO"

    # Runtime role (non-owner; row-level security applies).
    database_url: SecretStr
    # Schema owner, used by Alembic only.
    migration_database_url: SecretStr | None = None

    # Better Auth JWT verification.
    auth_jwks_url: str
    auth_jwt_issuer: str
    auth_jwt_audience: str
    auth_jwt_algorithms: list[str] = Field(default_factory=lambda: ["EdDSA"])
    # Minimum seconds between JWKS refetches triggered by an unknown `kid`.
    auth_jwks_min_refresh_interval: int = 30
    auth_jwt_leeway_seconds: int = 10

    app_base_url: str = "http://localhost:3000"
    invitation_ttl_hours: int = 168

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_starttls: bool = False
    email_from: str = "KonaSight <no-reply@konasight.local>"

    # Signs short-lived integration connect state (HMAC). Required for integrations.
    app_secret_key: SecretStr | None = None

    # Background jobs (Celery).
    redis_url: str = "redis://localhost:6379/0"

    # Microsoft Entra discovery integration: a multi-tenant app registration with the
    # Microsoft Graph application permission Application.Read.All (see README).
    entra_client_id: str | None = None
    entra_client_secret: SecretStr | None = None
    entra_login_base_url: str = "https://login.microsoftonline.com"
    entra_graph_base_url: str = "https://graph.microsoft.com/v1.0"
    integration_sync_interval_hours: int = 6
    integration_connect_ttl_minutes: int = 15

    @property
    def entra_configured(self) -> bool:
        return bool(self.entra_client_id and self.entra_client_secret and self.app_secret_key)

    @property
    def entra_redirect_uri(self) -> str:
        return f"{self.app_base_url}/integrations/microsoft-entra/callback"

    @property
    def is_production(self) -> bool:
        return self.environment is Environment.PRODUCTION


@lru_cache
def get_settings() -> Settings:
    return Settings()  # values come from the environment
