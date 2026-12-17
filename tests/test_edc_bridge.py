"""Unit tests for EDC bridge with mocked management API."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sharing.edc.bridge import sync_grant_to_edc
from sharing.edc.settings import clear_edc_settings_cache


@pytest.fixture(autouse=True)
def _edc_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EDC_ENABLED", "true")
    monkeypatch.setenv("EDC_PARTICIPANT_ID", "nestos")
    monkeypatch.setenv("EDC_MANAGEMENT_URL", "http://localhost:19181")
    monkeypatch.setenv("EDC_PEER_PARTICIPANT_ID", "sandanski")
    monkeypatch.setenv("EDC_PEER_PROTOCOL_URL", "http://localhost:29181")
    monkeypatch.setenv("EDC_TRANSFER_JWT_SECRET", "test-secret-for-edc-transfer-tokens")
    clear_edc_settings_cache()
    yield
    clear_edc_settings_cache()


@pytest.mark.asyncio
async def test_sync_grant_raises_when_enabled_but_misconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from db.models.data_share import DataShareGrant, DataShareRequest
    from sharing.edc.bridge import EdcBridgeError, sync_grant_to_edc
    from sharing.models import ShareRequestStatus

    monkeypatch.setenv("EDC_ENABLED", "true")
    monkeypatch.delenv("EDC_PARTICIPANT_ID", raising=False)
    monkeypatch.delenv("EDC_MANAGEMENT_URL", raising=False)
    monkeypatch.delenv("EDC_TRANSFER_JWT_SECRET", raising=False)
    clear_edc_settings_cache()

    request = DataShareRequest(
        request_id="req-misconfig",
        dataset_id="nestos-municipal-observations",
        provider_pilot="nestos",
        consumer_pilot="sandanski",
        requested_by="sub-1",
        requested_by_name="Researcher",
        purpose="cross-border-research",
        status=ShareRequestStatus.APPROVED,
        policy_id="cross-pilot-municipal",
        odrl_offer={},
    )
    grant = DataShareGrant(
        grant_id="grant-misconfig",
        request_id=request.request_id,
        dataset_id=request.dataset_id,
        provider_pilot="nestos",
        consumer_pilot="sandanski",
        granted_to_roles=["researcher"],
        granted_to_sub="sub-1",
        expires_at=datetime.now(UTC) + timedelta(days=90),
    )
    with pytest.raises(EdcBridgeError, match="not configured"):
        await sync_grant_to_edc(MagicMock(), grant, request)


@pytest.mark.asyncio
async def test_sync_grant_sets_agreement_id() -> None:
    from db.models.data_share import DataShareGrant, DataShareRequest
    from sharing.models import ShareRequestStatus

    request = DataShareRequest(
        request_id="req-edc-1",
        dataset_id="nestos-municipal-observations",
        provider_pilot="nestos",
        consumer_pilot="sandanski",
        requested_by="sub-1",
        requested_by_name="Researcher",
        purpose="cross-border-research",
        status=ShareRequestStatus.APPROVED,
        policy_id="cross-pilot-municipal",
        odrl_offer={},
    )
    grant = DataShareGrant(
        grant_id="grant-edc-1",
        request_id=request.request_id,
        dataset_id=request.dataset_id,
        provider_pilot="nestos",
        consumer_pilot="sandanski",
        granted_to_roles=["researcher"],
        granted_to_sub="sub-1",
        expires_at=datetime.now(UTC) + timedelta(days=90),
    )
    session = MagicMock()

    with patch(
        "sharing.edc.bridge.EdcManagementClient.create_contract_negotiation",
        new_callable=AsyncMock,
        return_value={"contractAgreementId": "agreement-test-1"},
    ):
        result = await sync_grant_to_edc(session, grant, request)

    assert result is not None
    assert grant.edc_agreement_id == "agreement-test-1"
    assert grant.edc_asset_id == "geotwin:nestos-municipal-observations"
    assert session.add.called