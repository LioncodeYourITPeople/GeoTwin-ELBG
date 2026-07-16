from functools import lru_cache
from typing import Any

import jwt
from jwt import PyJWKClient

from auth.config import AuthSettings, get_auth_settings
from auth.exceptions import AuthenticationError
from auth.models import user_from_token


class KeycloakVerifier:
    """Validate Keycloak-issued JWT access tokens from any configured pilot realm."""

    def __init__(self, settings: AuthSettings | None = None):
        self.settings = settings or get_auth_settings()
        self._jwks_clients: dict[str, PyJWKClient] = {
            realm: PyJWKClient(
                self.settings.jwks_url_for_realm(realm),
                cache_keys=True,
                lifespan=300,
            )
            for realm in self.settings.realms
        }

    def verify_token(self, token: str) -> dict[str, Any]:
        if not token or not token.strip():
            raise AuthenticationError("Missing access token")

        try:
            unverified = jwt.decode(
                token,
                options={
                    "verify_signature": False,
                    "verify_exp": False,
                    "verify_aud": False,
                    "verify_iss": False,
                },
            )
        except jwt.InvalidTokenError as exc:
            raise AuthenticationError("Invalid access token") from exc

        issuer = unverified.get("iss")
        if not isinstance(issuer, str) or not issuer:
            raise AuthenticationError("Access token missing issuer")

        realm = self.settings.realm_from_issuer(issuer)
        if realm is None:
            raise AuthenticationError("Access token issuer is not an allowed realm")

        jwks_client = self._jwks_clients[realm]

        try:
            signing_key = jwks_client.get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256", "RS384", "RS512", "ES256", "ES384", "ES512"],
                issuer=self.settings.issuer_for_realm(realm),
                audience=self._audience(),
                options={
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iss": True,
                    "verify_aud": self.settings.keycloak_verify_audience,
                },
            )
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationError("Access token has expired") from exc
        except jwt.InvalidTokenError as exc:
            raise AuthenticationError("Invalid access token") from exc

        self._validate_authorized_party(payload)
        return payload

    def authenticate(self, token: str):
        payload = self.verify_token(token)
        return user_from_token(payload, client_id=self.settings.keycloak_client_id)

    def _audience(self) -> str | None:
        if not self.settings.keycloak_verify_audience:
            return None
        return self.settings.keycloak_audience or self.settings.keycloak_client_id

    def _validate_authorized_party(self, payload: dict[str, Any]) -> None:
        azp = payload.get("azp")
        if azp and azp not in self.settings.allowed_azp_clients:
            raise AuthenticationError("Token was not issued for this client")


@lru_cache
def get_verifier() -> KeycloakVerifier:
    return KeycloakVerifier()
