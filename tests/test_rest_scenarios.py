"""Tests for what-if scenario REST API routes."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.dependencies.roles import RequireAuthenticated
from app.main import app
from ml.inference.errors import ModelNotFoundError
from ml.whatif.readiness import ScenarioReadiness
from ml.whatif.runs import ScenarioRun
from tests.test_api import _override_user


def _sample_run(*, run_id: str = "run-1", name: str = "Traffic -20%") -> ScenarioRun:
    run = ScenarioRun.start(
        scenario_name=name,
        scenario_definition={
            "name": name,
            "description": "Test scenario",
            "interventions": [{"type": "traffic_reduction", "params": {"percent": 20}}],
        },
    )
    run.run_id = run_id
    run.finish("success")
    run.impacts = [
        {
            "pilot_case": "nestos",
            "horizon_hours": 48,
            "baseline_pm25": 42.0,
            "scenario_pm25": 38.0,
            "delta_pm25": -4.0,
            "delta_pm25_pct": -9.5,
            "baseline_no2": 30.0,
            "scenario_no2": 28.0,
            "delta_no2": -2.0,
            "delta_no2_pct": -6.7,
            "baseline_risk_level": "medium",
            "scenario_risk_level": "low",
            "risk_level_change": "improved",
            "trend": "improved",
        },
    ]
    run.model_versions = {"lstm": "v1", "rf": "v1"}
    run.started_at = datetime(2025, 6, 1, tzinfo=UTC)
    run.finished_at = datetime(2025, 6, 1, 0, 5, tzinfo=UTC)
    return run


def test_scenario_readiness_requires_authentication() -> None:
    client = TestClient(app)
    response = client.get("/api/ml/scenarios/readiness")
    assert response.status_code == 401


def test_scenario_readiness_for_authenticated_user() -> None:
    readiness = ScenarioReadiness(
        lstm_ready=True,
        random_forest_ready=True,
        dataset_ready=True,
        lstm_model_dir="/models/lstm",
        rf_model_dir="/models/rf",
        dataset_dir="/data",
        dataset_train_rows=120,
        lookback_steps=24,
        live_rows_per_pilot={"nestos": 30, "sandanski": 30},
        dataset_rows_per_pilot={"nestos": 120, "sandanski": 120},
        live_inference_checked=True,
        ready=True,
        message=None,
    )
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch("app.routers.scenarios.check_scenario_readiness", return_value=readiness):
            client = TestClient(app)
            response = client.get("/api/ml/scenarios/readiness")
        assert response.status_code == 200
        payload = response.json()
        assert payload["ready"] is True
        assert payload["dataset_train_rows"] == 120
    finally:
        app.dependency_overrides.clear()


def test_scenario_run_maps_model_not_found_to_503() -> None:
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch(
            "app.routers.scenarios._execute_scenario_pipeline",
            side_effect=ModelNotFoundError("LSTM model not found"),
        ):
            client = TestClient(app)
            response = client.post(
                "/api/ml/scenarios/run?sync=true",
                json={
                    "scenario": {
                        "name": "Test",
                        "interventions": [
                            {"type": "traffic_reduction", "params": {"percent": 20}},
                        ],
                    },
                },
            )
        assert response.status_code == 503
        assert "make ml.train" in response.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_scenario_run_starts_async_by_default() -> None:
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch("app.routers.scenarios.execute_scenario_run") as mock_task:
            mock_task.defer_async = AsyncMock(return_value=7)
            client = TestClient(app)
            response = client.post(
                "/api/ml/scenarios/run",
                json={
                    "scenario": {
                        "name": "Async test",
                        "interventions": [
                            {"type": "traffic_reduction", "params": {"percent": 10}},
                        ],
                    },
                },
            )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "running"
        assert payload["finished_at"] is None
        assert payload["run_id"]
        assert payload["job_id"] == 7
        mock_task.defer_async.assert_called_once()
    finally:
        app.dependency_overrides.clear()


def test_scenario_export_csv() -> None:
    run = _sample_run()
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch("app.routers.scenarios.load_run_or_raise", return_value=run):
            client = TestClient(app)
            response = client.get(f"/api/ml/scenarios/runs/{run.run_id}/export?format=csv")
        assert response.status_code == 200
        assert "text/csv" in response.headers["content-type"]
        body = response.content.decode("utf-8")
        assert "GeoTwin what-if scenario export" in body
        assert "nestos" in body
        assert "delta_pm25" not in body  # header uses human labels
    finally:
        app.dependency_overrides.clear()


def test_scenario_export_json() -> None:
    run = _sample_run()
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch("app.routers.scenarios.load_run_or_raise", return_value=run):
            client = TestClient(app)
            response = client.get(f"/api/ml/scenarios/runs/{run.run_id}/export?format=json")
        assert response.status_code == 200
        payload = response.json()
        assert payload["run_id"] == run.run_id
        assert payload["impacts"][0]["pilot_case"] == "nestos"
    finally:
        app.dependency_overrides.clear()


def test_scenario_brief_html() -> None:
    run = _sample_run()
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch("app.routers.scenarios.load_run_or_raise", return_value=run):
            client = TestClient(app)
            response = client.get(f"/api/ml/scenarios/runs/{run.run_id}/brief")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert run.scenario_name in response.text
        assert "Executive summary" in response.text
    finally:
        app.dependency_overrides.clear()


def test_scenario_compare_export_csv() -> None:
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch("app.routers.scenarios.comparison_to_csv", return_value=b"pilot,horizon\n"):
            client = TestClient(app)
            response = client.post(
                "/api/ml/scenarios/compare/export?format=csv",
                json={
                    "baseline_run_id": "baseline-id",
                    "scenario_run_ids": ["scenario-a"],
                },
            )
        assert response.status_code == 200
        assert response.content == b"pilot,horizon\n"
    finally:
        app.dependency_overrides.clear()


def test_scenario_interventions_list() -> None:
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        client = TestClient(app)
        response = client.get("/api/ml/scenarios/interventions")
        assert response.status_code == 200
        payload = response.json()
        assert len(payload["interventions"]) >= 1
        assert payload["interventions"][0]["type"]
    finally:
        app.dependency_overrides.clear()
