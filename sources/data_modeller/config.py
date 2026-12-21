"""Configuration for EU LDT Data Modeller API access."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

GEOTWIN_DM_REFERENCE_NAMES: tuple[str, ...] = (
    "geotwin_air_quality_observed",
    "geotwin_weather_observed",
    "geotwin_point_of_interest",
)

DM_BACKEND_CONTAINER = "geotwin-dm-backend"

REPO_ROOT = Path(__file__).resolve().parents[2]
PRESETS_PATH = REPO_ROOT / "data-modeller" / "presets" / "geotwin-schemas.json"


class DataModellerSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_url: str = Field(default="http://127.0.0.1:3010", validation_alias="DM_API_URL")
    keycloak_url: str = Field(default="http://localhost:8080", validation_alias="KEYCLOAK_URL")
    seed_realm: str = Field(default="nestos", validation_alias="DM_SEED_REALM")
    oidc_client_id: str = Field(default="tool9", validation_alias="DM_OIDC_CLIENT_ID")
    seed_username: str = Field(default="demo", validation_alias="DM_SEED_USERNAME")
    seed_password: str = Field(default="demo1234", validation_alias="DM_SEED_PASSWORD")
    timeout: float = Field(default=60.0, validation_alias="DM_HTTP_TIMEOUT")

    @property
    def is_configured(self) -> bool:
        return bool(self.api_url.strip() and self.seed_username and self.seed_password)


@lru_cache
def get_data_modeller_settings() -> DataModellerSettings:
    return DataModellerSettings()


def data_modeller_is_configured(settings: DataModellerSettings | None = None) -> bool:
    return (settings or get_data_modeller_settings()).is_configured