"""Tests for ML inference REST API routes."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.dependencies.roles import RequireAdmin, RequireAuthenticated
from app.main import app
from ml.inference.orchestrator import InferencePipelineResult
from ml.inference.runs import InferenceRun
from tests.test_api import _override_user


def _sample_pipeline_result() -> InferencePipelineResult:
    run = InferenceRun.start("full")
    run.finish("success")
    run.metrics = {
        "forecast_points": 2,
        "risk_scores": 1,
        "forecast_entities_published": 2,
        "risk_entities_published": 1,
        "alerts_triggered": 0,
        "duration_ms": 150,
    }
    return InferencePipelineResult(run=run)


def test_inference_run_requires_admin():
    client = TestClient(app)
    response = client.post("/api/ml/inference/run", json={})
    assert response.status_code == 401


def test_inference_run_for_admin():
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    try:
        with patch(
            "app.routers.ml.run_inference_pipeline",
            return_value=_sample_pipeline_result(),
        ):
            client = TestClient(app)
            response = client.post(
                "/api/ml/inference/run?sync=true",
                json={"publish": True},
            )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "success"
        assert payload["mode"] == "full"
        assert "run_id" in payload
    finally:
        app.dependency_overrides.clear()


def test_inference_forecast_mode():
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    try:
        with patch(
            "app.routers.ml.run_inference_pipeline",
            return_value=_sample_pipeline_result(),
        ) as mock_run:
            client = TestClient(app)
            response = client.post("/api/ml/inference/forecast?sync=true", json={})
        assert response.status_code == 200
        config = mock_run.call_args[0][0]
        assert config.mode == "lstm"
    finally:
        app.dependency_overrides.clear()


def test_inference_status_for_researcher():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch(
            "app.routers.ml.inference_status",
            return_value={
                "lstm_model_available": False,
                "rf_model_available": False,
                "lstm_model_dir": "/tmp/lstm",
                "rf_model_dir": "/tmp/rf",
                "latest_run": None,
                "next_ml_forecast": datetime(2025, 6, 2, 6, 30, tzinfo=UTC).isoformat(),
                "next_ml_score": None,
            },
        ):
            client = TestClient(app)
            response = client.get("/api/ml/inference/status")
        assert response.status_code == 200
        payload = response.json()
        assert payload["lstm_model_available"] is False
        assert payload["next_ml_forecast"] is not None
    finally:
        app.dependency_overrides.clear()


def test_inference_runs_list():
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        run = InferenceRun.start("rf")
        run.finish("success")
        with patch("app.routers.ml.list_inference_runs", return_value=[run]):
            client = TestClient(app)
            response = client.get("/api/ml/inference/runs")
        assert response.status_code == 200
        payload = response.json()
        assert len(payload["runs"]) == 1
        assert payload["runs"][0]["mode"] == "rf"
    finally:
        app.dependency_overrides.clear()
