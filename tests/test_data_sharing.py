"""Integration and unit tests for REST-based sovereign data sharing."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from auth.keycloak_roles import ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE, ROLE_RESEARCHER
from auth.models import User
from app.dependencies.auth import get_optional_user
from app.dependencies.roles import RequireAuthenticated
from app.main import app
from catalog.dcat import get_dataset
from sharing.access import is_public_observation_entity, is_public_broker_entity
from sharing.odrl import build_odrl_offer, list_policy_ids, summarize_policy
from sharing.models import ShareRequestStatus


@pytest.fixture
async def clean_share_tables(fresh_db_engine):
    """Truncate data-sharing tables so DB-backed tests start from a clean slate.

    These tests run against the shared dev Postgres; leftover rows from prior
    runs or manual dashboard use would otherwise break isolation assertions.
    """
    from offline_stubs import integration_enabled, postgres_reachable

    if not integration_enabled():
        pytest.skip("Set GEOTWIN_INTEGRATION=1 for data-sharing integration tests")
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


def _override_user(*roles: str, pilot_case: str | None = None):
    claims: dict[str, object] = {}
    if pilot_case:
        claims["pilotCase"] = pilot_case

    def dependency() -> User:
        return User(
            sub=f"user-{'-'.join(roles)}-{pilot_case or 'none'}",
            username=f"user_{pilot_case or roles[0]}",
            roles=frozenset(roles),
            claims=claims,
        )

    return dependency


def test_odrl_policies_load() -> None:
    policy_ids = list_policy_ids()
    assert "cross-pilot-municipal" in policy_ids
    summary = summarize_policy("cross-pilot-municipal")
    assert summary.duration_days == 90
    offer = build_odrl_offer(
        policy_id="cross-pilot-municipal",
        dataset_id="nestos-municipal-observations",
        provider_pilot="nestos",
        consumer_pilot="sandanski",
        purpose="cross-border-research",
    )
    assert offer["@type"] == "odrl:Offer"


def test_restricted_datasets_exist() -> None:
    nestos = get_dataset("nestos-municipal-observations")
    sandanski = get_dataset("sandanski-municipal-observations")
    assert nestos is not None
    assert sandanski is not None
    assert nestos.owner_pilot == "nestos"
    assert sandanski.owner_pilot == "sandanski"
    assert nestos.policy_id == "cross-pilot-municipal"


def test_public_observation_filters_municipal_source() -> None:
    municipal_entity = {
        "type": "AirQualityObserved",
        "pilotCase": {"type": "Property", "value": "nestos"},
        "dataSource": {"type": "Property", "value": "municipal"},
    }
    cams_entity = {
        "type": "AirQualityObserved",
        "pilotCase": {"type": "Property", "value": "nestos"},
        "dataSource": {"type": "Property", "value": "CAMS"},
    }
    assert is_public_observation_entity(municipal_entity, "AirQualityObserved") is False
    assert is_public_observation_entity(cams_entity, "AirQualityObserved") is True


def test_public_broker_entity_filters_municipal() -> None:
    entity = {
        "type": "AirQualityObserved",
        "pilotCase": {"type": "Property", "value": "nestos"},
        "dataSource": {"type": "Property", "value": "municipal"},
    }
    assert is_public_broker_entity(entity) is False


def test_open_history_excludes_municipal_rows() -> None:
    client = TestClient(app)
    with patch("app.routers.open_data.list_recent_observations", new_callable=AsyncMock) as mock_rows:
        from types import SimpleNamespace

        mock_rows.return_value = [
            SimpleNamespace(
                id=1,
                entity_id="urn:ngsi-ld:AirQualityObserved:test:municipal",
                entity_type="AirQualityObserved",
                observed_at=datetime.now(UTC),
                source="notification",
                created_at=datetime.now(UTC),
                payload={
                    "type": "AirQualityObserved",
                    "pilotCase": {"value": "nestos"},
                    "dataSource": {"value": "municipal"},
                },
            ),
            SimpleNamespace(
                id=2,
                entity_id="urn:ngsi-ld:AirQualityObserved:test:cams",
                entity_type="AirQualityObserved",
                observed_at=datetime.now(UTC),
                source="notification",
                created_at=datetime.now(UTC),
                payload={
                    "type": "AirQualityObserved",
                    "pilotCase": {"value": "nestos"},
                    "dataSource": {"value": "CAMS"},
                },
            ),
        ]
        response = client.get("/api/open/ngsi-ld/history")
        assert response.status_code == 200
        payload = response.json()
        assert payload["total"] == 1
        assert payload["items"][0]["entity_id"].endswith("cams")


def test_sandanski_user_denied_nestos_distribution_without_grant() -> None:
    from sharing.models import AccessDecision

    app.dependency_overrides[get_optional_user] = _override_user(
        ROLE_MUNICIPAL_EMPLOYEE,
        pilot_case="sandanski",
    )
    with patch(
        "app.routers.sharing.resolve_dataset_access",
        new_callable=AsyncMock,
        return_value=AccessDecision(
            allowed=False,
            reason="grant_required",
            dataset_id="nestos-municipal-observations",
        ),
    ):
        try:
            client = TestClient(app)
            response = client.get(
                "/api/sharing/datasets/nestos-municipal-observations/distribution/nestos-municipal-history"
            )
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_share_request_approve_access_revoke_flow(clean_share_tables) -> None:
    from db.session import AsyncSessionLocal
    from sharing.workflow import (
        create_share_request,
        decide_share_request,
        list_audit_events,
        list_active_grants,
        revoke_grant,
    )
    from sharing.access import can_access_dataset

    researcher = User(
        sub="researcher-sandanski",
        username="researcher",
        roles=frozenset({ROLE_RESEARCHER}),
        claims={"pilotCase": "sandanski"},
    )
    nestos_admin = User(
        sub="admin-nestos",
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
            assert request.status == ShareRequestStatus.PENDING

            denied = await can_access_dataset(
                session,
                researcher,
                "nestos-municipal-observations",
            )
            assert denied.allowed is False

            await decide_share_request(
                session,
                nestos_admin,
                request_id=request.request_id,
                action="approve",
                rationale="Approved for cross-border research",
            )

            grants = await list_active_grants(session, researcher, dataset_id="nestos-municipal-observations")
            assert len(grants) == 1

            allowed = await can_access_dataset(
                session,
                researcher,
                "nestos-municipal-observations",
            )
            assert allowed.allowed is True
            assert allowed.grant_id == grants[0].grant_id

            audit = await list_audit_events(session, request_id=request.request_id)
            event_types = {event.event_type for event in audit}
            assert "request_created" in event_types
            assert "request_approved" in event_types

            await revoke_grant(session, nestos_admin, grant_id=grants[0].grant_id)
            denied_again = await can_access_dataset(
                session,
                researcher,
                "nestos-municipal-observations",
            )
            assert denied_again.allowed is False
        except Exception as exc:
            if "data_share_requests" in str(exc) or "does not exist" in str(exc):
                pytest.skip("Data sharing tables not migrated")
            raise


@pytest.mark.asyncio
async def test_expired_grant_denies_access(clean_share_tables) -> None:
    from db.session import AsyncSessionLocal
    from db.models.data_share import DataShareGrant, DataShareRequest
    from sharing.access import can_access_dataset
    import uuid

    researcher = User(
        sub="researcher-expiry",
        username="researcher",
        roles=frozenset({ROLE_RESEARCHER}),
    )

    async with AsyncSessionLocal() as session:
        try:
            request = DataShareRequest(
                request_id=str(uuid.uuid4()),
                dataset_id="nestos-municipal-observations",
                provider_pilot="nestos",
                consumer_pilot="sandanski",
                requested_by=researcher.sub,
                requested_by_name="researcher",
                purpose="cross-border-research",
                status=ShareRequestStatus.APPROVED,
                policy_id="cross-pilot-municipal",
                odrl_offer={},
            )
            grant = DataShareGrant(
                grant_id=str(uuid.uuid4()),
                request_id=request.request_id,
                dataset_id="nestos-municipal-observations",
                provider_pilot="nestos",
                consumer_pilot="sandanski",
                granted_to_roles=[ROLE_RESEARCHER],
                granted_to_sub=researcher.sub,
                expires_at=datetime.now(UTC) - timedelta(days=1),
            )
            session.add(request)
            await session.flush()
            session.add(grant)
            await session.commit()

            decision = await can_access_dataset(
                session,
                researcher,
                "nestos-municipal-observations",
            )
            assert decision.allowed is False
        except Exception as exc:
            if "does not exist" in str(exc) and "relation" in str(exc):
                pytest.skip("Data sharing tables not migrated")
            raise


def test_share_request_api_create() -> None:
    app.dependency_overrides[RequireAuthenticated] = _override_user(
        ROLE_RESEARCHER,
        pilot_case="sandanski",
    )
    mock_request = type(
        "Req",
        (),
        {
            "request_id": "req-1",
            "dataset_id": "nestos-municipal-observations",
            "provider_pilot": "nestos",
            "consumer_pilot": "sandanski",
            "requested_by": "user",
            "requested_by_name": "User",
            "purpose": "cross-border-research",
            "status": ShareRequestStatus.PENDING,
            "policy_id": "cross-pilot-municipal",
            "odrl_offer": {},
            "decided_by": None,
            "decided_by_name": None,
            "decided_at": None,
            "decision_rationale": None,
            "created_at": datetime.now(UTC),
            "updated_at": datetime.now(UTC),
        },
    )()
    with patch(
        "app.routers.sharing.create_share_request",
        new_callable=AsyncMock,
        return_value=mock_request,
    ):
        try:
            client = TestClient(app)
            response = client.post(
                "/api/sharing/requests",
                json={
                    "dataset_id": "nestos-municipal-observations",
                    "consumer_pilot": "sandanski",
                    "purpose": "cross-border-research",
                },
            )
            assert response.status_code == 201
            assert response.json()["dataset_id"] == "nestos-municipal-observations"
        finally:
            app.dependency_overrides.clear()
