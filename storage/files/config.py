from functools import lru_cache
from urllib.parse import urlparse

from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class GarageSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    garage_port: int = Field(default=3900, validation_alias="GARAGE_PORT")
    garage_s3_endpoint: str | None = Field(
        default=None,
        validation_alias="GARAGE_S3_ENDPOINT",
    )
    garage_s3_public_endpoint: str | None = Field(
        default=None,
        validation_alias="GARAGE_S3_PUBLIC_ENDPOINT",
    )
    garage_web_public_endpoint: str = Field(
        default="http://localhost:3902",
        validation_alias="GARAGE_WEB_PUBLIC_ENDPOINT",
    )
    garage_web_host: str | None = Field(
        default=None,
        validation_alias="GARAGE_WEB_HOST",
    )
    garage_region: str = Field(default="garage", validation_alias="GARAGE_REGION")
    garage_bucket: str = Field(
        default="geotwin-media",
        validation_alias="GARAGE_BUCKET",
    )
    garage_access_key: str = Field(default="", validation_alias="GARAGE_ACCESS_KEY")
    garage_secret_key: str = Field(default="", validation_alias="GARAGE_SECRET_KEY")

    @model_validator(mode="after")
    def default_endpoints_and_web_host(self) -> "GarageSettings":
        if not self.garage_s3_endpoint:
            self.garage_s3_endpoint = f"http://localhost:{self.garage_port}"
        if not self.garage_s3_public_endpoint:
            self.garage_s3_public_endpoint = self.garage_s3_endpoint
        if not self.garage_web_host:
            self.garage_web_host = f"{self.garage_bucket}.web.garage.localhost"
        return self

    @computed_field
    @property
    def is_configured(self) -> bool:
        return bool(
            self.garage_access_key
            and self.garage_secret_key
            and self.garage_bucket
            and self.garage_s3_endpoint,
        )


@lru_cache
def get_garage_settings() -> GarageSettings:
    return GarageSettings()


def build_public_object_url(storage_key: str, settings: GarageSettings | None = None) -> str:
    """Public browser URL via Garage's website endpoint (requires `make garage.setup`)."""
    cfg = settings or get_garage_settings()
    parsed = urlparse(cfg.garage_web_public_endpoint)
    scheme = parsed.scheme or "http"
    port = parsed.port
    port_suffix = f":{port}" if port else ""
    key = storage_key.lstrip("/")
    return f"{scheme}://{cfg.garage_web_host}{port_suffix}/{key}"


def build_garage_web_base_url(settings: GarageSettings | None = None) -> str:
    """Root URL for the Garage website endpoint (virtual-host based, not localhost)."""
    cfg = settings or get_garage_settings()
    parsed = urlparse(cfg.garage_web_public_endpoint)
    scheme = parsed.scheme or "http"
    port = parsed.port
    port_suffix = f":{port}" if port else ""
    return f"{scheme}://{cfg.garage_web_host}{port_suffix}/"
