from functools import lru_cache

from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_KEYCLOAK_REALMS = ("nestos", "sandanski")


def _parse_realms(raw: str | None, legacy: str | None) -> tuple[str, ...]:
    if raw and raw.strip():
        realms = tuple(part.strip() for part in raw.split(",") if part.strip())
        if realms:
            return realms
    if legacy and legacy.strip():
        return (legacy.strip(),)
    return DEFAULT_KEYCLOAK_REALMS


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
    keycloak_realms: str = Field(
        default="nestos,sandanski",
        validation_alias="KEYCLOAK_REALMS",
        description="Comma-separated pilot Keycloak realm names.",
    )
    keycloak_realm: str | None = Field(
        default=None,
        validation_alias="KEYCLOAK_REALM",
        description="Legacy single realm; used only when KEYCLOAK_REALMS is empty.",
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
    def realms(self) -> tuple[str, ...]:
        return _parse_realms(self.keycloak_realms, self.keycloak_realm)

    @computed_field
    @property
    def primary_realm(self) -> str:
        return self.realms[0]

    @computed_field
    @property
    def issuer(self) -> str:
        """Primary realm issuer (back-compat for callers expecting a single issuer)."""
        return self.issuer_for_realm(self.primary_realm)

    @computed_field
    @property
    def jwks_url(self) -> str:
        return self.jwks_url_for_realm(self.primary_realm)

    @computed_field
    @property
    def openid_configuration_url(self) -> str:
        return f"{self.issuer}/.well-known/openid-configuration"

    @computed_field
    @property
    def allowed_issuers(self) -> frozenset[str]:
        return frozenset(self.issuer_for_realm(realm) for realm in self.realms)

    @computed_field
    @property
    def allowed_azp_clients(self) -> frozenset[str]:
        return frozenset(
            {
                self.keycloak_client_id,
                self.keycloak_dashboard_client_id,
            },
        )

    def issuer_for_realm(self, realm: str) -> str:
        assert self.keycloak_url is not None
        return f"{self.keycloak_url.rstrip('/')}/realms/{realm}"

    def jwks_url_for_realm(self, realm: str) -> str:
        return f"{self.issuer_for_realm(realm)}/protocol/openid-connect/certs"

    def realm_from_issuer(self, issuer: str) -> str | None:
        prefix = f"{self.keycloak_url.rstrip('/')}/realms/"
        if not issuer.startswith(prefix):
            return None
        realm = issuer[len(prefix) :].strip("/")
        return realm if realm in self.realms else None


@lru_cache
def get_auth_settings() -> AuthSettings:
    return AuthSettings()
