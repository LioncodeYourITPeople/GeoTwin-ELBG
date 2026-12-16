"""Unit tests for EDC transfer JWT."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from sharing.edc.settings import clear_edc_settings_cache
from sharing.edc.transfer_token import (
    TransferTokenError,
    decode_transfer_token,
    mint_transfer_token,
)


@pytest.fixture(autouse=True)
def _edc_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EDC_ENABLED", "true")
    monkeypatch.setenv("EDC_PARTICIPANT_ID", "nestos")
    monkeypatch.setenv("EDC_MANAGEMENT_URL", "http://localhost:19181")
    monkeypatch.setenv("EDC_TRANSFER_JWT_SECRET", "test-secret-for-edc-transfer-tokens")
    clear_edc_settings_cache()
    yield
    clear_edc_settings_cache()


def test_mint_and_decode_transfer_token() -> None:
    exp = datetime.now(UTC) + timedelta(days=30)
    token = mint_transfer_token(
        grant_id="grant-1",
        dataset_id="nestos-municipal-observations",
        consumer_pilot="sandanski",
        expires_at=exp,
    )
    claims = decode_transfer_token(token)
    assert claims.grant_id == "grant-1"
    assert claims.dataset_id == "nestos-municipal-observations"
    assert claims.consumer_pilot == "sandanski"


def test_decode_rejects_tampered_token() -> None:
    exp = datetime.now(UTC) + timedelta(days=1)
    token = mint_transfer_token(
        grant_id="g",
        dataset_id="nestos-municipal-observations",
        consumer_pilot="sandanski",
        expires_at=exp,
    )
    with pytest.raises(TransferTokenError):
        decode_transfer_token(token + "x")