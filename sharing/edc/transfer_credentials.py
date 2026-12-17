"""Mint-on-demand transfer JWT + distribution URL for an active grant."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from db.models.data_share import DataShareGrant

from sharing.edc.distributions import protected_api_distribution
from sharing.edc.settings import get_edc_settings
from sharing.edc.transfer_token import TransferTokenError, mint_transfer_token


class TransferCredentialsError(RuntimeError):
    """Cannot issue transfer credentials."""


@dataclass(frozen=True, slots=True)
class TransferCredentials:
    grant_id: str
    dataset_id: str
    distribution_id: str
    distribution_url: str
    transfer_token: str
    expires_at: datetime
    edc_agreement_id: str | None
    edc_asset_id: str | None


def transfer_credentials_for_grant(grant: DataShareGrant) -> TransferCredentials:
    settings = get_edc_settings()
    if not settings.enabled:
        raise TransferCredentialsError("EDC bridge is disabled (EDC_ENABLED=false)")
    config_err = settings.configuration_error()
    if config_err:
        raise TransferCredentialsError(config_err)

    dist = protected_api_distribution(grant.dataset_id)
    if dist is None:
        raise TransferCredentialsError(
            f"No protected API distribution for dataset {grant.dataset_id}"
        )
    distribution_id, distribution_url = dist

    try:
        token = mint_transfer_token(
            grant_id=grant.grant_id,
            dataset_id=grant.dataset_id,
            consumer_pilot=grant.consumer_pilot,
            expires_at=grant.expires_at,
        )
    except TransferTokenError as exc:
        raise TransferCredentialsError(str(exc)) from exc

    return TransferCredentials(
        grant_id=grant.grant_id,
        dataset_id=grant.dataset_id,
        distribution_id=distribution_id,
        distribution_url=distribution_url,
        transfer_token=token,
        expires_at=grant.expires_at,
        edc_agreement_id=grant.edc_agreement_id,
        edc_asset_id=grant.edc_asset_id,
    )