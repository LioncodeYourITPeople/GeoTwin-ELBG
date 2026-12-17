"""Grant-scoped JWT for EDC HttpData transfers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from sharing.edc.settings import get_edc_settings

TOKEN_AUDIENCE = "geotwin-edc-transfer"
TOKEN_ISSUER = "geotwin-sharing"
TOKEN_LEEWAY_SECONDS = 30


@dataclass(frozen=True, slots=True)
class TransferTokenClaims:
    grant_id: str
    dataset_id: str
    consumer_pilot: str


class TransferTokenError(ValueError):
    """Invalid or expired transfer token."""


def _secret() -> str:
    secret = get_edc_settings().transfer_jwt_secret
    if not secret:
        raise TransferTokenError("EDC_TRANSFER_JWT_SECRET is not configured")
    return secret


def mint_transfer_token(
    *,
    grant_id: str,
    dataset_id: str,
    consumer_pilot: str,
    expires_at: datetime,
) -> str:
    now = datetime.now(UTC)
    exp = min(expires_at, now + timedelta(days=90))
    payload = {
        "iss": TOKEN_ISSUER,
        "aud": TOKEN_AUDIENCE,
        "sub": grant_id,
        "grant_id": grant_id,
        "dataset_id": dataset_id,
        "consumer_pilot": consumer_pilot.strip().lower(),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, _secret(), algorithm="HS256")


def decode_transfer_token(token: str) -> TransferTokenClaims:
    try:
        payload = jwt.decode(
            token,
            _secret(),
            algorithms=["HS256"],
            audience=TOKEN_AUDIENCE,
            issuer=TOKEN_ISSUER,
            leeway=TOKEN_LEEWAY_SECONDS,
        )
    except jwt.InvalidTokenError as exc:
        raise TransferTokenError(str(exc)) from exc

    grant_id = payload.get("grant_id")
    dataset_id = payload.get("dataset_id")
    consumer_pilot = payload.get("consumer_pilot")
    if not all(isinstance(value, str) and value for value in (grant_id, dataset_id, consumer_pilot)):
        raise TransferTokenError("transfer token missing required claims")
    return TransferTokenClaims(
        grant_id=grant_id,
        dataset_id=dataset_id,
        consumer_pilot=consumer_pilot,
    )