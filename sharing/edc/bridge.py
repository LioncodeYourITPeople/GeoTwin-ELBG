"""Sync REST share grants with EDC contract negotiations."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from catalog.dcat import get_dataset
from db.models.data_share import DataShareAuditEvent, DataShareGrant, DataShareRequest
from db.session import AsyncSessionLocal
from sharing.edc.catalog_sync import sync_restricted_catalog
from sharing.edc.client import EdcClientError, EdcManagementClient
from sharing.edc.policy_map import contract_policy_for_grant
from sharing.edc.settings import EdcSettings, asset_id_for_dataset, get_edc_settings
from sharing.edc.transfer_credentials import (
    TransferCredentialsError,
    transfer_credentials_for_grant,
)

logger = logging.getLogger(__name__)


class EdcBridgeError(RuntimeError):
    """EDC sync failed after REST grant mutation."""


def _edc_settings_for_bridge() -> tuple[EdcSettings | None, str | None]:
    """Return (settings, error). settings is None when the bridge is disabled."""
    settings = get_edc_settings()
    if not settings.enabled:
        return None, None
    config_err = settings.configuration_error()
    if config_err:
        return None, config_err
    return settings, None


async def bootstrap_catalog() -> list[dict[str, Any]]:
    return await sync_restricted_catalog()


async def sync_grant_to_edc(
    session: AsyncSession,
    grant: DataShareGrant,
    request: DataShareRequest,
) -> dict[str, Any] | None:
    """Sync an approved grant to EDC within the caller's transaction."""
    settings, config_err = _edc_settings_for_bridge()
    if config_err:
        raise EdcBridgeError(config_err)
    if settings is None:
        return None
    dataset = get_dataset(grant.dataset_id)
    if dataset is None or not dataset.owner_pilot:
        return None
    if not settings.owns_dataset_pilot(dataset.owner_pilot):
        logger.info(
            "EDC sync skipped: dataset %s not owned by participant %s",
            grant.dataset_id,
            settings.participant_id,
        )
        return None

    asset_id = asset_id_for_dataset(grant.dataset_id)
    grant.edc_asset_id = asset_id

    transfer_token = ""
    try:
        transfer_token = transfer_credentials_for_grant(grant).transfer_token
    except TransferCredentialsError:
        logger.warning("EDC transfer token not minted during sync for grant %s", grant.grant_id)

    peer_id = settings.peer_for_pilot(grant.consumer_pilot) or grant.consumer_pilot
    peer_address = settings.peer_protocol_url or settings.protocol_url or settings.management_url
    if not peer_address:
        await _append_audit_event(
            session,
            "edc_sync_failed",
            request_id=request.request_id,
            grant_id=grant.grant_id,
            payload={"error": "missing peer protocol URL"},
        )
        if settings.required:
            raise EdcBridgeError("EDC peer protocol URL is not configured")
        return None

    policy = contract_policy_for_grant(
        request.policy_id,
        purpose=request.purpose,
        consumer_pilot=grant.consumer_pilot,
    )

    try:
        client = EdcManagementClient(settings)
        negotiation = await client.create_contract_negotiation(
            asset_id=asset_id,
            counterparty_id=peer_id,
            counterparty_address=peer_address,
            policy=policy,
        )
    except EdcClientError as exc:
        await _append_audit_event(
            session,
            "edc_sync_failed",
            request_id=request.request_id,
            grant_id=grant.grant_id,
            payload={"error": str(exc)},
        )
        if settings.required:
            raise EdcBridgeError(str(exc)) from exc
        return None

    agreement_id = negotiation.get("contractAgreementId")
    if not agreement_id and isinstance(negotiation.get("contractNegotiation"), dict):
        agreement_id = negotiation["contractNegotiation"].get("contractAgreementId")
    agreement_id = agreement_id or negotiation.get("@id") or f"agreement-{uuid.uuid4()}"

    grant.edc_agreement_id = str(agreement_id)
    await _append_audit_event(
        session,
        "edc_agreement_synced",
        request_id=request.request_id,
        grant_id=grant.grant_id,
        payload={
            "edc_agreement_id": grant.edc_agreement_id,
            "edc_asset_id": asset_id,
            "transfer_token_preview": (transfer_token[:16] + "...") if transfer_token else None,
        },
    )
    return {
        "edc_agreement_id": grant.edc_agreement_id,
        "edc_asset_id": asset_id,
        "transfer_token": transfer_token,
    }


async def sync_revoke_to_edc(
    session: AsyncSession,
    grant: DataShareGrant,
) -> None:
    settings, config_err = _edc_settings_for_bridge()
    if config_err:
        raise EdcBridgeError(config_err)
    if settings is None or not grant.edc_agreement_id:
        return
    try:
        client = EdcManagementClient(settings)
        await client.terminate_agreement(grant.edc_agreement_id)
    except EdcClientError as exc:
        await _append_audit_event(
            session,
            "edc_sync_failed",
            grant_id=grant.grant_id,
            payload={"phase": "revoke", "error": str(exc)},
        )
        if settings.required:
            raise EdcBridgeError(str(exc)) from exc
        return

    await _append_audit_event(
        session,
        "edc_agreement_terminated",
        grant_id=grant.grant_id,
        payload={"edc_agreement_id": grant.edc_agreement_id},
    )


async def on_grant_revoked(grant_id: str) -> None:
    """Post-commit revoke hook (optional; workflow uses sync_revoke_to_edc)."""
    async with AsyncSessionLocal() as session:
        grant = await _load_grant(session, grant_id)
        if grant is None:
            return
        await sync_revoke_to_edc(session, grant)
        await session.commit()


async def _load_grant(session: AsyncSession, grant_id: str) -> DataShareGrant | None:
    result = await session.execute(
        select(DataShareGrant).where(DataShareGrant.grant_id == grant_id)
    )
    return result.scalar_one_or_none()


async def _append_audit_event(
    session: AsyncSession,
    event_type: str,
    *,
    request_id: str | None = None,
    grant_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> None:
    session.add(
        DataShareAuditEvent(
            event_id=str(uuid.uuid4()),
            request_id=request_id,
            grant_id=grant_id,
            event_type=event_type,
            actor_sub=None,
            actor_sub_hash=None,
            actor_name="system",
            payload=payload or {},
        )
    )


async def ping_management() -> bool:
    settings, config_err = _edc_settings_for_bridge()
    if settings is None or config_err:
        return False
    try:
        client = EdcManagementClient(settings)
        return await client.ping()
    except EdcClientError:
        return False