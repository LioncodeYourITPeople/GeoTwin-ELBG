from functools import lru_cache

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

from broker.context import ETSI_DEFAULT_CONTEXT


class ScorpioSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    scorpio_enabled: bool = Field(default=True, validation_alias="SCORPIO_ENABLED")
    scorpio_url: str = Field(
        default="http://localhost:9090",
        validation_alias="SCORPIO_URL",
    )
    scorpio_timeout: float = Field(default=10.0, validation_alias="SCORPIO_TIMEOUT")
    json_ld_context: str = Field(
        default=ETSI_DEFAULT_CONTEXT,
        validation_alias="SCORPIO_JSON_LD_CONTEXT",
    )
    backend_public_url: str = Field(
        default="http://localhost:8000",
        validation_alias="BACKEND_PUBLIC_URL",
    )
    notification_callback_url: str | None = Field(
        default=None,
        validation_alias="NGSI_NOTIFICATION_CALLBACK_URL",
    )
    notification_secret: str | None = Field(
        default=None,
        validation_alias="NGSI_NOTIFICATION_SECRET",
    )
    use_remote_context: bool = Field(
        default=False,
        validation_alias="SCORPIO_USE_REMOTE_CONTEXT",
    )
    strict_validation: bool = Field(
        default=False,
        validation_alias="NGSI_STRICT_VALIDATION",
    )

    @computed_field
    @property
    def notification_endpoint(self) -> str:
        if self.notification_callback_url:
            return self.notification_callback_url.rstrip("/")
        return f"{self.backend_public_url.rstrip('/')}/api/ngsi-ld/notifications"

    @computed_field
    @property
    def is_configured(self) -> bool:
        return self.scorpio_enabled and bool(self.scorpio_url.strip())

    @computed_field
    @property
    def api_base_url(self) -> str:
        base = self.scorpio_url.rstrip("/")
        return f"{base}/ngsi-ld/v1"


@lru_cache
def get_broker_settings() -> ScorpioSettings:
    return ScorpioSettings()


def build_json_ld_link_header(context_url: str) -> dict[str, str]:
    return {
        "Link": (
            f'<{context_url}>; rel="http://www.w3.org/ns/ld#context"; '
            "type=\"application/ld+json\""
        ),
    }
