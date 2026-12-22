"""Local E2E: approve with EDC mock → transfer credentials → distribution via JWT only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from auth.keycloak_roles import ROLE_ADMIN, ROLE_RESEARCHER
from auth.models import User
from app.dependencies.roles import RequireAuthenticated
from app.main import app
from sharing.edc.settings import clear_edc_settings_cache
from sharing.edc.transfer_token import mint_transfer_token


@pytest.fixture
async def clean_share_tables(fresh_db_engine):
    from offline_stubs import integration_enabled, postgres_reachable

    if not integration_enabled():
        pytest.skip("Set GEOTWIN_INTEGRATION=1 for EDC local E2E tests")
    if not postgres_reachable():
        pytest.skip("PostgreSQL is not reachable")

    from sqlalchemy import text

    async with fresh_db_engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE data_share_audit_events, data_share_grants, "
                "data_share_requests RESTART IDENTITY CASCADE"
            )
        )
    yield


@pytest.fixture(autouse=True)
def _edc_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EDC_ENABLED", "true")
    monkeypatch.setenv("EDC_PARTICIPANT_ID", "nestos")
    monkeypatch.setenv("EDC_MANAGEMENT_URL", "http://localhost:19181")
    monkeypatch.setenv("EDC_PEER_PARTICIPANT_ID", "sandanski")
    monkeypatch.setenv("EDC_PEER_PROTOCOL_URL", "http://localhost:29181")
    monkeypatch.setenv("EDC_TRANSFER_JWT_SECRET", "test-secret-for-edc-transfer-tokens")
    monkeypatch.setenv("API_PUBLIC_URL", "http://localhost:8000")
    clear_edc_settings_cache()
    yield
    clear_edc_settings_cache()


def _researcher_override() -> User:
    return User(
        sub="researcher-sandanski-e2e",
        username="researcher",
        roles=frozenset({ROLE_RESEARCHER}),
        claims={"pilotCase": "sandanski"},
    )


@pytest.mark.asyncio
async def test_edc_transfer_credentials_and_distribution_jwt(clean_share_tables) -> None:
    from db.session import AsyncSessionLocal
    from sharing.workflow import create_share_request, decide_share_request

    researcher = _researcher_override()
    nestos_admin = User(
        sub="admin-nestos-e2e",
        username="nestos_admin",
        roles=frozenset({ROLE_ADMIN}),
        claims={"pilotCase": "nestos"},
    )

    async with AsyncSessionLocal() as session:
        try:
            request = await create_share_request(
                session,
                researcher,
                dataset_id="nestos-municipal-observations",
                consumer_pilot="sandanski",
            )
            with patch(
                "sharing.edc.bridge.EdcManagementClient.create_contract_negotiation",
                new_callable=AsyncMock,
                return_value={"contractAgreementId": "agreement-e2e-1"},
            ):
                await decide_share_request(
                    session,
                    nestos_admin,
                    request_id=request.request_id,
                    action="approve",
                )

            from sqlalchemy import select
            from db.models.data_share import DataShareGrant

            result = await session.execute(
                select(DataShareGrant).where(DataShareGrant.request_id == request.request_id)
            )
            grant = result.scalar_one()
            grant_id = grant.grant_id
        except Exception as exc:
            if "data_share_requests" in str(exc) or "does not exist" in str(exc):
                pytest.skip("Data sharing tables not migrated")
            raise

    app.dependency_overrides[RequireAuthenticated] = lambda: researcher
    try:
        client = TestClient(app)
        creds_resp = client.get(f"/api/sharing/grants/{grant_id}/transfer-credentials")
        assert creds_resp.status_code == 200
        creds = creds_resp.json()
        assert creds["dataset_id"] == "nestos-municipal-observations"
        assert creds["distribution_id"] == "nestos-municipal-history"
        assert creds["transfer_token"]
        assert creds["edc_agreement_id"] == "agreement-e2e-1"

        observation_rows = [
            SimpleNamespace(
                id=1,
                entity_id="urn:ngsi-ld:AirQualityObserved:e2e",
                entity_type="AirQualityObserved",
                observed_at=datetime.now(UTC),
                source="municipal",
                created_at=datetime.now(UTC),
                payload={"type": "AirQualityObserved"},
            )
        ]
        with patch(
            "app.routers.sharing.list_observations",
            new_callable=AsyncMock,
            return_value=observation_rows,
        ):
            dist_resp = client.get(
                creds["distribution_url"].replace("http://localhost:8000", ""),
                headers={"Authorization": f"Bearer {creds['transfer_token']}"},
            )
        assert dist_resp.status_code == 200
        body = dist_resp.json()
        assert body["dataset_id"] == "nestos-municipal-observations"
        assert len(body["items"]) == 1
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_transfer_credentials_forbidden_for_unrelated_user(clean_share_tables) -> None:
    from db.session import AsyncSessionLocal
    from db.models.data_share import DataShareGrant, DataShareRequest
    from sharing.models import ShareRequestStatus
    import uuid

    grant_id = str(uuid.uuid4())
    async with AsyncSessionLocal() as session:
        try:
            session.add(
                DataShareRequest(
                    request_id="req-forbidden",
                    dataset_id="nestos-municipal-observations",
                    provider_pilot="nestos",
                    consumer_pilot="sandanski",
                    requested_by="other",
                    requested_by_name="Other",
                    purpose="cross-border-research",
                    status=ShareRequestStatus.APPROVED,
                    policy_id="cross-pilot-municipal",
                    odrl_offer={},
                )
            )
            session.add(
                DataShareGrant(
                    grant_id=grant_id,
                    request_id="req-forbidden",
                    dataset_id="nestos-municipal-observations",
                    provider_pilot="nestos",
                    consumer_pilot="sandanski",
                    granted_to_roles=[ROLE_RESEARCHER],
                    granted_to_sub="other-user",
                    expires_at=datetime.now(UTC) + timedelta(days=30),
                )
            )
            await session.commit()
        except Exception as exc:
            if "data_share_requests" in str(exc) or "does not exist" in str(exc):
                pytest.skip("Data sharing tables not migrated")
            raise

    outsider = User(
        sub="outsider",
        username="outsider",
        roles=frozenset({ROLE_RESEARCHER}),
        claims={"pilotCase": "nestos"},
    )
    app.dependency_overrides[RequireAuthenticated] = lambda: outsider
    try:
        client = TestClient(app)
        response = client.get(f"/api/sharing/grants/{grant_id}/transfer-credentials")
        assert response.status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_distribution_rejects_transfer_token_for_wrong_dataset() -> None:
    token = mint_transfer_token(
        grant_id="grant-mismatch",
        dataset_id="nestos-municipal-observations",
        consumer_pilot="sandanski",
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    client = TestClient(app)
    response = client.get(
        "/api/sharing/datasets/sandanski-municipal-observations/distribution/"
        "sandanski-municipal-history",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "transfer_token_dataset_mismatch"