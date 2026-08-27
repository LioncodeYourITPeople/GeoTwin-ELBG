"""Twin Manager v2 management route and shape smoke tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from auth.models import User
from app.dependencies.roles import RequireAdmin, RequireAuthenticated
from app.main import app
from app.tm import alerts as tm_mod


def _override_user(*roles: str, pilot_case: str = "nestos"):
    user = User(
        sub="test-user",
        username="tester",
        roles=frozenset(roles),
        claims={"pilotCase": pilot_case},
    )

    def dependency() -> User:
        return user

    return dependency


def test_tm_extended_capability_routes_exist():
    client = TestClient(app)
    for method, path in (
        ("GET", "/api/tm/alerts/some-id"),
        ("POST", "/api/tm/alerts/some-id/acknowledge"),
        ("POST", "/api/tm/alerts/some-id/dismiss"),
        ("POST", "/api/tm/ml/jobs/train-lstm/run"),
        ("GET", "/api/tm/ml/jobs/train-lstm/runs"),
        ("GET", "/api/tm/jobs"),
        ("GET", "/api/tm/jobs/worker"),
        ("GET", "/api/tm/jobs/1"),
        ("GET", "/api/tm/jobs/1/result"),
        ("POST", "/api/tm/jobs/1/cancel"),
        ("POST", "/api/tm/jobs/1/retry"),
        ("GET", "/api/tm/map/layers/some-layer"),
        ("GET", "/api/tm/map/stations"),
        ("GET", "/api/tm/map/heatmap?metric=pm25"),
        ("GET", "/api/tm/map/basemap"),
        ("GET", "/api/tm/scenarios/runs"),
        ("GET", "/api/tm/privacy/me/export"),
        ("GET", "/api/tm/compliance/ai-notice"),
    ):
        response = client.request(method, path)
        assert response.status_code not in {404, 405}, f"{method} {path} -> {response.status_code}"


def test_tm_platform_options_shape():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)
    try:
        response = client.get("/api/tm/platform/options")
        assert response.status_code == 200
        payload = response.json()
        assert {"pilots", "entityTypes"} <= set(payload)
        assert all("id" in p and "label" in p for p in payload["pilots"])
        assert {p["id"] for p in payload["pilots"]} >= {"nestos", "sandanski"}
        assert all("id" in t and "label" in t for t in payload["entityTypes"])
        assert any(t["id"] == "AirQualityObserved" for t in payload["entityTypes"])
        for key in (
            "mapMetrics",
            "mapIndicators",
            "pipelineGraphs",
            "mlModels",
            "mlStages",
            "reportTypes",
            "scenarioMethods",
            "sensitivityMethods",
            "roles",
        ):
            assert key in payload
            assert isinstance(payload[key], list)
            for item in payload[key]:
                assert "id" in item and "label" in item
        assert "analyticsSeries" not in payload
        assert any(m["id"] == "pm25" for m in payload["mapMetrics"])
        assert any(r["id"] == "municipal-summary" for r in payload["reportTypes"])
        assert any(s["id"] == "staging" for s in payload["mlStages"])
        types = {item["id"]: item for item in payload["scenarioInterventionTypes"]}
        assert types["traffic_reduction"]["requiresGeometry"] is True
        assert types["greening"]["requiresGeometry"] is True
        assert types["industrial_reduction"]["requiresGeometry"] is True
        assert types["road_closure"]["requiresGeometry"] is True
    finally:
        app.dependency_overrides.clear()


def test_tm_platform_analytics_components_shape():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)
    analytics = MagicMock()
    analytics.model_dump = MagicMock(
        return_value={
            "summary": {
                "live_entities": 12,
                "total_historized_observations": 100,
                "total_layers": 4,
            },
            "observations_by_day": [
                {"name": "Aug 01", "value": 3, "category": "2026-08-01"},
            ],
            "historized_by_entity_type": [
                {"name": "AirQualityObserved", "value": 80, "category": "AirQualityObserved"},
            ],
            "live_by_entity_type": [
                {"name": "AirQualityObserved", "value": 5, "category": "AirQualityObserved"},
            ],
        }
    )
    try:
        with patch(
            "app.tm.platform.build_platform_analytics",
            new_callable=AsyncMock,
            return_value=analytics,
        ) as build:
            response = client.get(
                "/api/tm/platform/analytics",
                params={"from": "2026-08-01T00:00:00Z", "to": "2026-08-07T23:59:59Z"},
            )
        assert response.status_code == 200
        payload = response.json()
        assert "series" not in payload
        assert "components" in payload
        assert "updatedAt" in payload
        by_id = {c["id"]: c for c in payload["components"]}
        assert by_id["live_entities"]["type"] == "kpi"
        assert by_id["live_entities"]["data"] == [{"value": 12}]
        assert by_id["live_entities"]["encoding"] == {"value": "value"}
        assert by_id["observations_by_day"]["type"] == "line"
        assert by_id["observations_by_day"]["title"] == "Observations by day"
        assert by_id["observations_by_day"]["data"] == [{"t": "2026-08-01", "v": 3}]
        assert by_id["observations_by_day"]["encoding"] == {"x": "t", "y": "v"}
        assert by_id["historized_by_entity_type"]["type"] == "bar"
        assert by_id["live_by_entity_type"]["type"] == "bar"
        build.assert_awaited_once()
        assert build.await_args.kwargs["days"] == 7
    finally:
        app.dependency_overrides.clear()


def test_tm_overview_metrics_shape():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)
    try:
        with (
            patch("app.tm.platform.build_platform_overview", new_callable=AsyncMock) as overview,
            patch(
                "app.tm.platform.count_observations_by_entity_type",
                new_callable=AsyncMock,
                return_value={},
            ),
            patch("app.tm.platform.fetch_active_alerts", new_callable=AsyncMock, return_value=[]),
            patch("app.tm.platform.list_graph_names", return_value=["all", "eea"]),
            patch("app.tm.platform.external_api_sources", return_value=[object(), object()]),
        ):
            overview.return_value = MagicMock(groups=[])
            response = client.get("/api/tm/platform/overview")
        assert response.status_code == 200
        payload = response.json()
        assert isinstance(payload["metrics"], list)
        assert all("id" in m and "label" in m and "value" in m for m in payload["metrics"])
        assert "updatedAt" in payload
    finally:
        app.dependency_overrides.clear()


def test_tm_sources_items_envelope():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)
    try:
        source = MagicMock()
        source.model_dump = MagicMock(
            return_value={"id": "ecmwf", "name": "ECMWF", "configured": True}
        )
        with patch(
            "app.tm.sources.sources_mod.list_sources",
            new_callable=AsyncMock,
            return_value=MagicMock(sources=[source]),
        ):
            response = client.get("/api/tm/sources")
        assert response.status_code == 200
        payload = response.json()
        assert "items" in payload
        assert payload["items"][0]["id"] == "ecmwf"
        assert payload["items"][0]["name"] == "ECMWF"
    finally:
        app.dependency_overrides.clear()


def test_tm_me_includes_pilot_cases():
    app.dependency_overrides[RequireAuthenticated] = _override_user("admin", pilot_case="nestos")
    client = TestClient(app)
    try:
        with patch(
            "app.tm.privacy.allowed_pilot_cases",
            return_value=("nestos", "sandanski"),
        ):
            response = client.get("/api/tm/me")
        assert response.status_code == 200
        payload = response.json()
        assert payload["username"] == "tester"
        assert "admin" in payload["roles"]
        assert payload["pilotCases"] == ["nestos", "sandanski"]
        assert payload["sub"] == "test-user"
    finally:
        app.dependency_overrides.clear()


def test_tm_privacy_erasure_accepted():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)
    try:
        with patch(
            "app.routers.privacy.request_erasure",
            new_callable=AsyncMock,
            return_value=MagicMock(
                model_dump=MagicMock(
                    return_value={
                        "request_id": "er-1",
                        "status": "pending",
                        "message": "queued",
                    }
                )
            ),
        ):
            response = client.post("/api/tm/privacy/me/erasure-request", json={"rationale": "test"})
        assert response.status_code == 202
        payload = response.json()
        assert payload["accepted"] is True
        assert payload["requestId"] == "er-1"
        assert payload["status"] == "pending"
    finally:
        app.dependency_overrides.clear()


def test_tm_map_layers_have_name():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)
    try:
        with patch(
            "app.tm.map.list_map_layers",
            new_callable=AsyncMock,
            return_value={
                "items": [
                    {
                        "id": "aq_observations",
                        "title": "Air quality observations",
                        "kind": "vector_points",
                        "group": "environmental",
                        "geometry": "point",
                        "filter": {"entity_type": "AirQualityObserved"},
                    },
                    {
                        "id": "sentinel_ndvi_nestos",
                        "title": "Sentinel NDVI (Nestos)",
                        "kind": "raster_cog",
                        "group": "environmental",
                        "pilot_region": "nestos",
                        "indicator": "ndvi",
                    },
                ],
                "layer_groups": [],
                "total": 2,
            },
        ):
            response = client.get("/api/tm/map/layers")
        assert response.status_code == 200
        payload = response.json()
        aq = next(i for i in payload["items"] if i["id"] == "aq_observations")
        assert aq["name"] == "Air quality observations"
        assert aq["kind"] == "vector"
        assert aq["geometry"] == "point"
        assert aq["group"] == "environmental"
        assert aq["defaultEnabled"] is True
        assert aq["styleHints"]["metricProperty"] == "pm25"
        assert aq["styleHints"]["heatmap"] is True
        ndvi = next(i for i in payload["items"] if i["id"] == "sentinel_ndvi_nestos")
        assert ndvi["kind"] == "raster"
        assert ndvi["defaultEnabled"] is False
        assert ndvi["bbox"] == [24.55, 41.05, 24.85, 41.25]
    finally:
        app.dependency_overrides.clear()


def test_tm_layers_returns_raster_catalog():
    """GET /api/tm/layers is Twin Manager's Sentinel/openEO raster catalog."""
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)
    try:
        with patch(
            "app.tm.map.layers_mod.read_layers",
            new_callable=AsyncMock,
            return_value=MagicMock(
                model_dump=MagicMock(
                    return_value={
                        "items": [
                            {
                                "id": 42,
                                "indicator": "ndvi",
                                "pilot_region": "nestos",
                                "observed_at": "2026-08-01T00:00:00",
                                "composite_start": "2026-07-01T00:00:00",
                                "composite_end": "2026-08-01T00:00:00",
                                "storage_key": "rasters/ndvi.tif",
                                "public_url": None,
                                "crs": "EPSG:4326",
                                "stats": {},
                                "source_job_id": None,
                                "created_at": "2026-08-01T00:00:00",
                            }
                        ]
                    }
                )
            ),
        ):
            response = client.get("/api/tm/layers?limit=100")
        assert response.status_code == 200
        payload = response.json()
        assert payload["items"][0]["id"] == 42
        assert payload["items"][0]["indicator"] == "ndvi"
        assert payload["items"][0]["pilot_region"] == "nestos"
    finally:
        app.dependency_overrides.clear()


def test_tm_map_basemap():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)
    try:
        response = client.get("/api/tm/map/basemap")
        assert response.status_code == 200
        payload = response.json()
        assert len(payload["center"]) == 2
        assert len(payload["bbox"]) == 4
        assert isinstance(payload["zoom"], int | float)
    finally:
        app.dependency_overrides.clear()


def test_tm_map_stations_passes_broker_offset():
    """Direct calls to broker handlers must not leak FastAPI Query defaults."""
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)

    async def _list_entities(**kwargs):
        from fastapi.params import Query as QueryParam

        assert not isinstance(kwargs.get("offset"), QueryParam)
        assert not isinstance(kwargs.get("limit"), QueryParam)
        assert kwargs.get("offset") is None or isinstance(kwargs.get("offset"), int)
        return []

    try:
        with patch("app.tm.map.broker_mod.list_entities", side_effect=_list_entities):
            response = client.get("/api/tm/map/stations")
        assert response.status_code == 200
        assert response.json() == {"items": []}
    finally:
        app.dependency_overrides.clear()


def test_tm_alerts_ack_dismiss_flow():
    tm_mod._ALERT_STATE.clear()
    app.dependency_overrides[RequireAuthenticated] = _override_user("municipal-employee")
    client = TestClient(app)

    alert_item = MagicMock()
    alert_item.model_dump = MagicMock(
        return_value={
            "entity_id": "urn:ngsi-ld:Alert:1",
            "pilot_case": "nestos",
            "pollutant": "pm25",
            "risk_level": "high",
            "observed_at": "2026-08-04T10:00:00Z",
            "origin_pilot": "nestos",
            "federation_kind": "local",
            "source": "inference",
            "value": 48.0,
            "threshold": 25.0,
        }
    )

    async def _list_active(**_kwargs):
        return MagicMock(items=[alert_item], total=1)

    try:
        with patch("app.tm.alerts.alerts_mod.list_active_alerts", side_effect=_list_active):
            active = client.get("/api/tm/alerts/active")
            assert active.status_code == 200
            items = active.json()["items"]
            assert len(items) == 1
            assert items[0]["id"] == "urn:ngsi-ld:Alert:1"
            assert items[0]["severity"] == "critical"

            ack = client.post("/api/tm/alerts/urn:ngsi-ld:Alert:1/acknowledge", json={"note": "seen"})
            assert ack.status_code == 200
            assert ack.json()["acknowledgedAt"]

            dismiss = client.post("/api/tm/alerts/urn:ngsi-ld:Alert:1/dismiss", json={})
            assert dismiss.status_code == 200
            assert dismiss.json()["dismissedAt"]

            active2 = client.get("/api/tm/alerts/active")
            assert active2.status_code == 200
            assert active2.json()["items"] == []
    finally:
        tm_mod._ALERT_STATE.clear()
        app.dependency_overrides.clear()


def test_tm_scenarios_runs_items_envelope():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)

    class _Run:
        def model_dump(self, mode: str = "json"):
            return {
                "run_id": "sc-1",
                "scenario_name": "traffic-reduction",
                "status": "ok",
                "started_at": "2026-08-04T12:00:00Z",
                "finished_at": "2026-08-04T12:05:00Z",
                "errors": [],
                "warnings": [],
                "impacts": [],
            }

    class _List:
        runs = [_Run()]

        def model_dump(self, mode: str = "json"):
            return {"runs": [r.model_dump(mode=mode) for r in self.runs]}

    try:
        with patch(
            "app.tm.scenarios.scenarios_mod.list_scenario_run_history",
            new_callable=AsyncMock,
            return_value=_List(),
        ):
            response = client.get("/api/tm/scenarios/runs")
        assert response.status_code == 200
        payload = response.json()
        assert "items" in payload
        assert payload["items"][0]["runId"] == "sc-1"
        assert payload["items"][0]["scenarioName"] == "traffic-reduction"
    finally:
        app.dependency_overrides.clear()


def test_tm_compliance_ai_notice_shape():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)
    try:
        with patch(
            "app.routers.compliance.get_ai_notice",
            new_callable=AsyncMock,
            return_value=MagicMock(
                model_dump=MagicMock(
                    return_value={
                        "disclaimer_en": "Advisory only.",
                        "regulation_refs": ["eu-ai-act"],
                        "processing_purpose": "air quality",
                    }
                )
            ),
        ):
            response = client.get("/api/tm/compliance/ai-notice")
        assert response.status_code == 200
        payload = response.json()
        assert payload["title"] == "AI system notice"
        assert payload["body"] == "Advisory only."
        assert payload["regulationRefs"] == ["eu-ai-act"]
        assert "updatedAt" in payload
    finally:
        app.dependency_overrides.clear()


def test_tm_ml_job_run_unknown_404():
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    app.dependency_overrides[RequireAuthenticated] = _override_user("admin")
    client = TestClient(app)
    try:
        job = MagicMock()
        job.id = "train-lstm"
        with patch(
            "app.tm.ml.ml_mod.list_ml_jobs",
            new_callable=AsyncMock,
            return_value=MagicMock(jobs=[job]),
        ):
            response = client.post("/api/tm/ml/jobs/no-such-job/run", json={})
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_tm_sensitivity_and_users_routes_exist():
    client = TestClient(app)
    for method, path in (
        ("POST", "/api/tm/sensitivity/run"),
        ("GET", "/api/tm/sensitivity/runs"),
        ("GET", "/api/tm/sensitivity/runs/sens-1"),
        ("GET", "/api/tm/sensitivity/runs/sens-1/export"),
        ("GET", "/api/tm/admin/users"),
        ("POST", "/api/tm/admin/users"),
        ("GET", "/api/tm/admin/users/demo"),
        ("PATCH", "/api/tm/admin/users/demo"),
        ("POST", "/api/tm/admin/users/demo/reset-password"),
    ):
        response = client.request(method, path, json={} if method in {"POST", "PATCH"} else None)
        assert response.status_code not in {404, 405}, f"{method} {path} -> {response.status_code}"


def test_tm_sensitivity_run_envelope():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)
    try:
        product = MagicMock()
        product.model_dump = MagicMock(
            return_value={
                "study_id": "sens-42",
                "name": "Study",
                "status": "success",
                "started_at": "2026-08-04T12:00:00Z",
                "finished_at": "2026-08-04T12:40:00Z",
                "methods": ["oat"],
                "rankings": [{"factor_id": "traffic_reduction.percent", "score": 0.62}],
                "sobol_result": None,
                "summary": {
                    "headline": "Traffic dominates",
                    "bullets": ["Cut traffic near schools"],
                    "caveat": "Advisory",
                    "locale": "en",
                },
            }
        )
        with patch(
            "app.tm.sensitivity.scenarios_mod.run_sensitivity_study_endpoint",
            new_callable=AsyncMock,
            return_value=product,
        ):
            response = client.post(
                "/api/tm/sensitivity/run",
                json={
                    "method": "oat",
                    "parameters": [
                        {"id": "traffic_cut", "low": 0, "high": 40, "baseline": 20}
                    ],
                    "pilotCases": ["nestos"],
                },
            )
        assert response.status_code == 200
        payload = response.json()
        assert payload["runId"] == "sens-42"
        assert payload["method"] == "oat"
        assert payload["status"] == "ok"
        assert payload["rankings"][0]["parameterId"] == "traffic_reduction.percent"
        assert payload["decisionBrief"]["title"] == "Traffic dominates"
    finally:
        app.dependency_overrides.clear()


def test_tm_sensitivity_runs_list_and_export():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    client = TestClient(app)
    try:
        summary = MagicMock()
        summary.model_dump = MagicMock(
            return_value={
                "study_id": "sens-1",
                "name": "S1",
                "status": "success",
                "started_at": "2026-08-04T12:00:00Z",
                "finished_at": None,
                "methods": ["sobol"],
                "headline": "ok",
            }
        )
        detail = MagicMock()
        detail.model_dump = MagicMock(
            return_value={
                "study_id": "sens-1",
                "name": "S1",
                "status": "success",
                "started_at": "2026-08-04T12:00:00Z",
                "finished_at": "2026-08-04T12:10:00Z",
                "methods": ["sobol"],
                "rankings": [],
                "sobol_result": {
                    "parameters": ["traffic_reduction.percent"],
                    "labels": ["Traffic"],
                    "first_order": {"traffic_reduction.percent": 0.41},
                    "total_order": {"traffic_reduction.percent": 0.55},
                    "first_order_conf": {},
                    "total_order_conf": {},
                    "n_samples": 128,
                },
                "summary": None,
            }
        )
        with (
            patch(
                "app.tm.sensitivity.scenarios_mod.list_sensitivity_study_history",
                new_callable=AsyncMock,
                return_value=MagicMock(
                    model_dump=MagicMock(return_value={"studies": [summary.model_dump()]})
                ),
            ),
            patch(
                "app.tm.sensitivity.scenarios_mod.get_sensitivity_study_endpoint",
                new_callable=AsyncMock,
                return_value=detail,
            ),
        ):
            listed = client.get("/api/tm/sensitivity/runs")
            exported = client.get("/api/tm/sensitivity/runs/sens-1/export")
        assert listed.status_code == 200
        assert listed.json()["items"][0]["runId"] == "sens-1"
        assert exported.status_code == 200
        assert exported.json()["runId"] == "sens-1"
        assert exported.json()["format"] == "json"
        assert exported.json()["data"]["runId"] == "sens-1"
        assert exported.json()["data"]["sobolIndices"][0]["parameterId"] == (
            "traffic_reduction.percent"
        )
    finally:
        app.dependency_overrides.clear()


def test_tm_admin_users_list_and_create():
    app.dependency_overrides[RequireAuthenticated] = _override_user("admin")
    client = TestClient(app)
    try:
        managed = {
            "username": "operator1",
            "email": "op@example.org",
            "enabled": True,
            "roles": ["municipal-employee"],
            "pilotCases": ["nestos"],
        }
        with (
            patch("auth.keycloak_admin.fetch_admin_token", return_value="tok"),
            patch(
                "auth.keycloak_admin.configured_realms",
                return_value=["nestos"],
            ),
            patch(
                "auth.keycloak_admin.list_managed_users",
                return_value=[managed],
            ),
            patch(
                "auth.keycloak_admin.create_managed_user",
                return_value=managed,
            ) as create,
        ):
            listed = client.get("/api/tm/admin/users?pilotCase=nestos")
            created = client.post(
                "/api/tm/admin/users",
                json={
                    "username": "operator1",
                    "email": "op@example.org",
                    "roles": ["municipal-employee"],
                    "pilotCases": ["nestos"],
                    "temporaryPassword": "TempPass123",
                },
            )
        assert listed.status_code == 200
        assert listed.json()["items"][0]["username"] == "operator1"
        assert created.status_code == 201
        assert created.json()["username"] == "operator1"
        create.assert_called_once()
    finally:
        app.dependency_overrides.clear()


def test_tm_admin_users_get_patch_reset():
    app.dependency_overrides[RequireAuthenticated] = _override_user("admin")
    client = TestClient(app)
    try:
        managed = {
            "id": "uid-1",
            "username": "operator1",
            "email": "op@example.org",
            "enabled": True,
            "roles": ["municipal-employee"],
            "pilotCases": ["nestos"],
        }
        with (
            patch("auth.keycloak_admin.fetch_admin_token", return_value="tok"),
            patch(
                "auth.keycloak_admin.configured_realms",
                return_value=["nestos"],
            ),
            patch(
                "auth.keycloak_admin.get_managed_user_by_username",
                return_value=managed,
            ),
            patch(
                "auth.keycloak_admin.find_user_by_username",
                return_value={"id": "uid-1", "username": "operator1"},
            ),
            patch(
                "auth.keycloak_admin.update_managed_user",
                return_value={**managed, "enabled": False},
            ),
            patch("auth.keycloak_admin.reset_user_password") as reset,
        ):
            got = client.get("/api/tm/admin/users/operator1")
            patched = client.patch(
                "/api/tm/admin/users/operator1",
                json={"enabled": False},
            )
            reset_resp = client.post(
                "/api/tm/admin/users/operator1/reset-password",
                json={"temporaryPassword": "NewTemp123", "temporary": True},
            )
        assert got.status_code == 200
        assert got.json()["username"] == "operator1"
        assert patched.status_code == 200
        assert patched.json()["enabled"] is False
        assert reset_resp.status_code == 200
        assert reset_resp.json() == {"accepted": True}
        reset.assert_called_once()
    finally:
        app.dependency_overrides.clear()


def test_tm_jobs_list_and_worker_shape():
    """GET /api/tm/jobs returns items envelope with camelCase fields."""
    from types import SimpleNamespace
    from app.dependencies.roles import RequireAdmin

    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    app.dependency_overrides[RequireAuthenticated] = _override_user("admin")
    job = SimpleNamespace(
        id=1,
        status="todo",
        task_name="scenarios:execute_scenario_run",
        queue="default",
        priority=0,
        attempts=0,
        scheduled_at=None,
        abort_requested=False,
        task_kwargs={"run_id": "run-1"},
        lock=None,
        queueing_lock=None,
    )
    try:
        with (
            patch("app.routers.jobs.get_app") as mock_get_app,
            patch(
                "app.routers.jobs.worker_status",
                return_value={
                    "running": True,
                    "pid": 42,
                    "log_file": "/tmp/jobs.log",
                    "state_dir": "/tmp",
                    "jobs_app": "tasks.app:app",
                },
            ),
        ):
            manager = SimpleNamespace(
                list_jobs_async=AsyncMock(return_value=[job]),
            )
            mock_get_app.return_value = SimpleNamespace(job_manager=manager)
            client = TestClient(app)
            listed = client.get("/api/tm/jobs")
            worker = client.get("/api/tm/jobs/worker")
        assert listed.status_code == 200, listed.text
        payload = listed.json()
        assert "items" in payload
        assert payload["total"] == 1
        assert payload["items"][0]["id"] == 1
        assert payload["items"][0]["taskName"] == "scenarios:execute_scenario_run"
        assert "task_name" not in payload["items"][0]
        assert worker.status_code == 200
        assert worker.json()["running"] is True
        assert worker.json()["pid"] == 42
        assert worker.json()["logFile"] == "/tmp/jobs.log"
    finally:
        app.dependency_overrides.clear()
