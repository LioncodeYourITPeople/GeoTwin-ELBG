import os

from fastapi.testclient import TestClient
import pytest
from unittest.mock import AsyncMock, patch

from auth.authorization import require_roles
from auth.exceptions import AuthorizationError
from auth.keycloak_roles import ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE, ROLE_RESEARCHER
from auth.models import User
from app.dependencies.roles import RequireAdmin, RequireAuthenticated
from app.main import app


def _override_user(*roles: str):
    user = User(sub="test-user", username="tester", roles=frozenset(roles))

    def dependency() -> User:
        return user

    return dependency


def test_health_check():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] in {"ok", "unavailable"}
    assert payload["garage"] in {"ok", "unavailable", "not_configured"}
    assert payload["scorpio"] in {"ok", "unavailable", "not_configured"}
    assert payload["sources_probed"] is False
    assert isinstance(payload["sources"], list)
    assert len(payload["sources"]) == 6
    assert payload["sources"][0]["source_id"]
    # Default health does not probe upstreams (keeps the endpoint fast).
    assert all(row.get("reachable") is None for row in payload["sources"] if row.get("configured"))
    assert payload["catalog"] == "ok"
    assert payload["map_layers"] == "ok"
    assert payload["dataspace"]["mode"] == "internal"
    assert payload["dataspace"]["status"] == "ok"
    assert isinstance(payload["dataspace"]["grants_active"], int)


def test_health_check_probes_sources_when_requested():
    client = TestClient(app)
    mocked = AsyncMock(
        return_value=[
            {
                "source_id": "eea",
                "configured": True,
                "reachable": True,
                "detail": None,
                "name": "EEA",
                "url": "https://eea.europa.eu",
                "description": "test",
            },
        ],
    )
    with patch("app.tm.health.check_all_sources_report", mocked):
        response = client.get("/health?sources=1")
    assert response.status_code == 200
    payload = response.json()
    assert payload["sources_probed"] is True
    assert payload["sources"][0]["reachable"] is True
    mocked.assert_awaited()
    kwargs = mocked.await_args.kwargs
    assert kwargs.get("probe") is True


def test_root_serves_infra_portal():
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    body = response.text
    assert "GeoTwin infrastructure" in body
    assert 'href="/docs"' in body
    assert "Keycloak admin" in body
    assert "GeoTwin dashboard" in body
    assert "geotwin-media.web.garage.localhost:3902/" in body
    assert "ngsi-ld/v1/entities?type=AirQualityObserved&amp;limit=1" in body


def test_me_requires_authentication():
    client = TestClient(app)
    response = client.get("/api/me")
    assert response.status_code == 401


def test_me_returns_profile_for_authenticated_user():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        client = TestClient(app)
        response = client.get("/api/me")
        assert response.status_code == 200
        payload = response.json()
        assert payload["username"] == "tester"
        assert payload["roles"] == ["researcher"]
    finally:
        app.dependency_overrides.clear()


def test_role_dependencies_enforce_platform_roles():
    outsider = User(sub="1", roles=frozenset({"offline_access"}))
    researcher = User(sub="2", roles=frozenset({ROLE_RESEARCHER}))
    operator = User(sub="3", roles=frozenset({ROLE_MUNICIPAL_EMPLOYEE}))
    admin = User(sub="4", roles=frozenset({ROLE_ADMIN}))

    authenticated = require_roles(ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE, ROLE_RESEARCHER)
    operator_only = require_roles(ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE)
    admin_only = require_roles(ROLE_ADMIN)

    with pytest.raises(AuthorizationError):
        authenticated(outsider)

    assert authenticated(researcher) is researcher
    assert operator_only(operator) is operator

    with pytest.raises(AuthorizationError):
        operator_only(researcher)

    assert admin_only(admin) is admin

    with pytest.raises(AuthorizationError):
        admin_only(operator)


def test_pipelines_list_for_admin():
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    try:
        client = TestClient(app)
        response = client.get("/api/pipelines")
        assert response.status_code == 200
        payload = response.json()
        assert any(graph["name"] == "cams_air_quality" for graph in payload["graphs"])
        assert any(graph["name"] == "cams_weather" for graph in payload["graphs"])
        assert any(graph["name"] == "cams_demo" for graph in payload["graphs"])
    finally:
        app.dependency_overrides.clear()


def test_pipelines_coverage_for_admin():
    from datetime import UTC, datetime

    app.dependency_overrides[RequireAdmin] = _override_user("admin")

  
    with patch(
        "broker.historization.list_distinct_observation_times",
        new_callable=AsyncMock,
    ) as mock_times:
        mock_times.return_value = [datetime(2024, 1, 1, 0, 0, tzinfo=UTC)]
        try:
            client = TestClient(app)
            response = client.get(
                "/api/pipelines/coverage",
                params={
                    "entity_type": "AirQualityObserved",
                    "since": "2024-01-01T00:00:00Z",
                    "until": "2024-01-02T00:00:00Z",
                },
            )
            assert response.status_code == 200
            payload = response.json()
            assert payload["entity_type"] == "AirQualityObserved"
            assert payload["expected_slots"] >= 1
            assert payload["covered_slots"] == 1
        finally:
            app.dependency_overrides.clear()


def test_pipelines_backfill_for_admin():
    from datetime import UTC, datetime

    from pipelines.backfill.orchestrator import BackfillResult

    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    started = datetime(2024, 1, 1, tzinfo=UTC)
    finished = datetime(2024, 1, 2, tzinfo=UTC)
    mock_result = BackfillResult(started_at=started, finished_at=finished)

    with patch("app.routers.pipelines.run_backfill", return_value=mock_result):
        try:
            client = TestClient(app)
            response = client.post(
                "/api/pipelines/backfill?sync=true",
                json={"until": "2024-01-01T00:00:00Z", "sources": ["cams"]},
            )
            assert response.status_code == 200
            payload = response.json()
            assert payload["status"] == "completed"
            assert payload["sources"] == ["cams"]
        finally:
            app.dependency_overrides.clear()


def test_platform_preflight_for_admin():
    app.dependency_overrides[RequireAdmin] = _override_user("admin")

    fake_report = {
        "checked_at": "2024-01-01T00:00:00+00:00",
        "checks": [
            {"id": "postgres", "label": "Postgres", "status": "ok", "detail": None},
        ],
    }
    with patch(
        "app.routers.platform.build_preflight_report",
        new_callable=AsyncMock,
        return_value=fake_report,
    ):
        try:
            client = TestClient(app)
            response = client.get("/api/platform/preflight")
            assert response.status_code == 200
            payload = response.json()
            assert payload["checks"][0]["id"] == "postgres"
        finally:
            app.dependency_overrides.clear()


def test_platform_preflight_requires_admin():
    client = TestClient(app)
    response = client.get("/api/platform/preflight")
    assert response.status_code == 401


def test_collected_data_clear_rejects_bad_phrase():
    from db.collected_data_clear import CollectedDataPreview

    app.dependency_overrides[RequireAdmin] = _override_user("admin")

    async def _preview() -> CollectedDataPreview:
        return CollectedDataPreview(table_counts={}, total_rows=0, local_artifact_actions=[])

    with patch(
        "app.routers.platform.preview_collected_data",
        new_callable=AsyncMock,
        side_effect=_preview,
    ):
        try:
            client = TestClient(app)
            response = client.post(
                "/api/platform/collected-data/clear",
                json={"confirm": True, "phrase": "wrong"},
            )
            assert response.status_code == 400
        finally:
            app.dependency_overrides.clear()


def test_sources_list_for_researcher():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        client = TestClient(app)
        response = client.get("/api/sources")
        assert response.status_code == 200
        payload = response.json()
        assert len(payload["sources"]) == 6
    finally:
        app.dependency_overrides.clear()


def test_platform_overview_requires_authentication():
    client = TestClient(app)
    response = client.get("/api/platform/overview")
    assert response.status_code == 401


@pytest.mark.asyncio
@pytest.mark.skipif(os.getenv("GEOTWIN_INTEGRATION") != "1", reason="Requires live PostgreSQL")
async def test_platform_analytics_build(fresh_db_engine):
    from app.platform_analytics import build_platform_analytics
    from db.session import get_async_session

    user = User(sub="test-user", username="tester", roles=frozenset({ROLE_ADMIN}))

    async for session in get_async_session():
        analytics = await build_platform_analytics(session, user)
        assert analytics.profile == "admin"
        assert set(analytics.allowed_pilot_cases) == {"nestos", "sandanski"}
        assert analytics.window_days == 30
        assert len(analytics.regional_comparison) == 2
        assert len(analytics.observations_by_day) == 30
        assert len(analytics.regional_observation_trends) == 60

        analytics_week = await build_platform_analytics(session, user, days=7)
        assert analytics_week.window_days == 7
        assert len(analytics_week.observations_by_day) == 7
        assert len(analytics_week.regional_observation_trends) == 14
        break


@pytest.mark.asyncio
@pytest.mark.skipif(os.getenv("GEOTWIN_INTEGRATION") != "1", reason="Requires live PostgreSQL")
async def test_platform_overview_build(fresh_db_engine):
    from app.platform_overview import build_platform_overview
    from db.session import get_async_session

    async for session in get_async_session():
        overview = await build_platform_overview(session)
        group_ids = {group.id for group in overview.groups}
        assert "datasets" in group_ids
        assert "entities" in group_ids
        assert "ml" in group_ids
        datasets = next(group for group in overview.groups if group.id == "datasets")
        assert any(row.id == "datasets-total" for row in datasets.rows)
        break


def test_platform_status_for_researcher():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        client = TestClient(app)
        response = client.get("/api/platform/status")
        assert response.status_code == 200
        payload = response.json()
        assert payload["dataspace"]["mode"] == "internal"
        assert payload["dataspace"]["status"] == "ok"
        assert isinstance(payload["dataspace"]["grants_active"], int)
    finally:
        app.dependency_overrides.clear()


def test_ml_jobs_list_for_researcher():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        client = TestClient(app)
        response = client.get("/api/ml/jobs")
        assert response.status_code == 200
        payload = response.json()
        job_ids = {job["id"] for job in payload["jobs"]}
        assert "build-dataset" in job_ids
        assert "train-lstm" in job_ids
        assert "train-random-forest" in job_ids
        assert "evaluate-random-forest" in job_ids
        assert "score-random-forest" in job_ids
    finally:
        app.dependency_overrides.clear()


def test_ml_ops_runs_for_researcher():
    from datetime import UTC, datetime

    from ml.ops.models import RunRecord, RunStatus

    sample_run = RunRecord(
        id="run-123",
        experiment_name="lstm-forecast",
        run_name="test",
        status=RunStatus.FINISHED,
        created_at=datetime.now(UTC),
    )
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch("app.routers.ml.list_runs", return_value=[sample_run]):
            client = TestClient(app)
            response = client.get("/api/ml/ops/runs?experiment=lstm-forecast")
        assert response.status_code == 200
        payload = response.json()
        assert payload["runs"][0]["id"] == "run-123"
        assert payload["runs"][0]["experiment_name"] == "lstm-forecast"
    finally:
        app.dependency_overrides.clear()


def test_ml_jobs_require_authentication():
    client = TestClient(app)
    response = client.get("/api/ml/jobs")
    assert response.status_code == 401


def test_ml_dataset_status_for_researcher():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        client = TestClient(app)
        response = client.get("/api/ml/datasets/status")
        assert response.status_code == 200
        payload = response.json()
        assert "exists" in payload
        assert payload["path"].endswith("dataset_manifest.json")
        assert not payload["path"].startswith("/Users")
        assert payload["path"].startswith(".geotwin/")
    finally:
        app.dependency_overrides.clear()


def test_ml_build_dataset_requires_authentication():
    client = TestClient(app)
    response = client.post("/api/ml/datasets/build", json={})
    assert response.status_code == 401


def test_layer_stats_serialization_is_valid_json():
    import json
    import math
    from datetime import UTC, datetime
    from types import SimpleNamespace

    from app.routers.layers import _serialize_layer

    layer = SimpleNamespace(
        id=1,
        indicator="ndvi",
        pilot_region="nestos",
        observed_at=datetime(2024, 6, 1, tzinfo=UTC),
        composite_start=datetime(2024, 5, 1, tzinfo=UTC),
        composite_end=datetime(2024, 6, 1, tzinfo=UTC),
        storage_key="layers/ndvi.tif",
        public_url=None,
        crs="EPSG:4326",
        stats={"mean": float("nan"), "max": float("inf"), "min": 0.1},
        source_job_id="job-1",
        created_at=datetime(2024, 6, 2, tzinfo=UTC),
    )
    item = _serialize_layer(layer)
    encoded = json.dumps(item.model_dump())
    parsed = json.loads(encoded)
    assert parsed["stats"]["mean"] is None
    assert parsed["stats"]["max"] is None
    assert parsed["stats"]["min"] == 0.1
    assert "NaN" not in encoded
