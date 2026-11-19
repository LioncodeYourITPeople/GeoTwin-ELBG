from functools import lru_cache

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_version: str = Field(
        default="0.1.0",
        validation_alias="API_VERSION",
        description="Platform software version reported by GET /api/twin.",
    )
    cors_origins: str = Field(
        default="http://localhost:3000",
        validation_alias="CORS_ORIGINS",
    )
    backend_port: int = Field(default=8000, validation_alias="BACKEND_PORT")
    dashboard_public_url: str = Field(
        default="http://localhost:3000",
        validation_alias="DASHBOARD_PUBLIC_URL",
        description="Public dashboard URL advertised in GET /api/twin links.dashboard.",
    )
    audit_pepper: str = Field(
        default="geotwin-gdpr-pseudonym-v1",
        validation_alias="AUDIT_PEPPER",
        description="Secret pepper for pseudonymizing user identifiers in audit logs (rotate in production).",
    )
    twin_manager_enabled: bool = Field(
        default=False,
        validation_alias="TWIN_MANAGER_ENABLED",
        description=(
            "When true, mount twin-manager.v2 routes (/api/twin, /api/tm/*). "
            "When false, only /api/* product routes are served (plus /health)."
        ),
    )
    backup_api_enabled: bool = Field(
        default=True,
        validation_alias="GEOTWIN_BACKUP_API",
        description=(
            "When true, admins can list/run local backups via /api/platform/backups "
            "(requires Docker on the worker host). Set false when the worker has no Docker."
        ),
    )

    @computed_field
    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
