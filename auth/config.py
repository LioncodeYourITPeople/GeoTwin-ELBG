from functools import lru_cache

from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthSettings(BaseSettings):
    """Keycloak OIDC settings loaded from environment / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    keycloak_bind_host: str = Field(
        default="127.0.0.1",
        validation_alias="KEYCLOAK_BIND_HOST",
    )
    keycloak_port: int = Field(
        default=8080,
        validation_alias="KEYCLOAK_PORT",
    )
    keycloak_url: str | None = Field(
        default=None,
        validation_alias="KEYCLOAK_URL",
        description="Keycloak base URL (no trailing slash).",
    )
    keycloak_realm: str = Field(
        default="geotwin",
        validation_alias="KEYCLOAK_REALM",
    )
    keycloak_client_id: str = Field(
        default="geotwin-api",
        validation_alias="KEYCLOAK_CLIENT_ID",
        description="Primary client for API role extraction (resource_access).",
    )
    keycloak_dashboard_client_id: str = Field(
        default="geotwin-dashboard",
        validation_alias="KEYCLOAK_DASHBOARD_CLIENT_ID",
        description="Dashboard OIDC client; its access tokens are accepted by the API.",
    )
    keycloak_verify_ssl: bool = Field(
        default=True,
        validation_alias="KEYCLOAK_VERIFY_SSL",
    )
    keycloak_verify_audience: bool = Field(
        default=False,
        validation_alias="KEYCLOAK_VERIFY_AUDIENCE",
        description="Verify JWT aud claim. Usually disabled for Keycloak access tokens.",
    )
    keycloak_audience: str | None = Field(
        default=None,
        validation_alias="KEYCLOAK_AUDIENCE",
        description="Optional audience override when verify_audience is enabled.",
    )

    @model_validator(mode="after")
    def default_keycloak_url(self) -> "AuthSettings":
        if not self.keycloak_url:
            self.keycloak_url = f"http://{self.keycloak_bind_host}:{self.keycloak_port}"
        return self

    @computed_field
    @property
    def issuer(self) -> str:
        assert self.keycloak_url is not None
        return f"{self.keycloak_url.rstrip('/')}/realms/{self.keycloak_realm}"

    @computed_field
    @property
    def jwks_url(self) -> str:
        return f"{self.issuer}/protocol/openid-connect/certs"

    @computed_field
    @property
    def openid_configuration_url(self) -> str:
        return f"{self.issuer}/.well-known/openid-configuration"

    @computed_field
    @property
    def allowed_azp_clients(self) -> frozenset[str]:
        return frozenset(
            {
                self.keycloak_client_id,
                self.keycloak_dashboard_client_id,
            },
        )


@lru_cache
def get_auth_settings() -> AuthSettings:
    return AuthSettings()
