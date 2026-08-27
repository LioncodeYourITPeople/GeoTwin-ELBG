"""Tests for sensitivity REST API routes."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.dependencies.roles import RequireAuthenticated
from app.main import app
from ml.sensitivity.narrative import SensitivitySummary
from ml.sensitivity.oat import OATCurve, OATResult
from ml.sensitivity.orchestrator import SensitivityStudyResult
from ml.sensitivity.quantify import QuantifiedImpact
from ml.sensitivity.rank import FactorRanking
from ml.sensitivity.runs import SensitivityStudy
from tests.test_api import _override_user


def _sample_study_result() -> SensitivityStudyResult:
    study = SensitivityStudy.start(
        name="Test study",
        problem={"output_metric": "delta_pm25_pct"},
        methods=["oat"],
    )
    study.finish("success")
    study.oat_result = OATResult(
        curves=(
            OATCurve(
                parameter="traffic_reduction.percent",
                label="Traffic reduction (percent)",
                values=[0.0, 20.0],
                outputs=[0.0, -10.0],
                impact_outputs=[
                    {
                        "delta_pm25": 0.0,
                        "delta_no2": 0.0,
                        "delta_pm25_pct": 0.0,
                        "delta_no2_pct": 0.0,
                    },
                    {
                        "delta_pm25": -4.0,
                        "delta_no2": -2.0,
                        "delta_pm25_pct": -10.0,
                        "delta_no2_pct": -5.0,
                    },
                ],
            ),
        ),
        output_metric="delta_pm25_pct",
    ).to_dict()
    study.quantified_impacts = [
        QuantifiedImpact(
            parameter="traffic_reduction.percent",
            label="Traffic reduction (percent)",
            at_value=20.0,
            unit="%",
            absolute_delta_pm25=-4.0,
            absolute_delta_no2=-2.0,
            relative_delta_pm25_pct=-10.0,
            relative_delta_no2_pct=-5.0,
            elasticity=-0.5,
        ).to_dict(),
    ]
    study.rankings = [
        FactorRanking(
            rank=1,
            factor_id="traffic_reduction.percent",
            label="Traffic reduction (percent)",
            impact_pm25_pct=-10.0,
            impact_pm25_abs=-4.0,
            direction="reduces",
            confidence="medium",
            score=10.0,
        ).to_dict(),
    ]
    study.summary = SensitivitySummary(
        headline="Traffic reduction is the strongest policy lever.",
        bullets=("Traffic reduction: -10.0% PM2.5 change at 20% intervention",),
        caveat="Estimates from statistical models.",
        locale="en",
    ).to_dict()
    study.started_at = datetime(2025, 6, 1, tzinfo=UTC)
    study.finished_at = datetime(2025, 6, 1, 0, 5, tzinfo=UTC)
    return SensitivityStudyResult(study=study)


def test_sensitivity_study_requires_authentication() -> None:
    client = TestClient(app)
    response = client.post("/api/ml/scenarios/sensitivity", json={})
    assert response.status_code == 401


def test_sensitivity_study_run_for_authenticated_user() -> None:
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch(
            "app.routers.scenarios.run_sensitivity_study",
            return_value=_sample_study_result(),
        ):
            client = TestClient(app)
            response = client.post(
                "/api/ml/scenarios/sensitivity?sync=true",
                json={
                    "name": "Test",
                    "methods": ["oat"],
                    "parameters": [
                        {
                            "intervention_type": "traffic_reduction",
                            "param_key": "percent",
                        },
                    ],
                },
            )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "success"
        assert payload["summary"]["headline"]
        assert len(payload["rankings"]) == 1
        assert "impact_intervals" in payload["rankings"][0]
        assert "impact_intervals" in payload["quantified_impacts"][0]
    finally:
        app.dependency_overrides.clear()


def test_sensitivity_study_get_not_found() -> None:
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch("app.routers.scenarios.get_sensitivity_study", return_value=None):
            client = TestClient(app)
            response = client.get("/api/ml/scenarios/sensitivity/missing-id")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_sensitivity_covariate_readiness_requires_authentication() -> None:
    client = TestClient(app)
    response = client.get("/api/ml/scenarios/sensitivity/readiness")
    assert response.status_code == 401


def test_sensitivity_covariate_readiness_for_authenticated_user() -> None:
    from ml.sensitivity.covariates import (
        LeverCovariateStatus,
        SensitivityCovariateReadiness,
    )

    readiness = SensitivityCovariateReadiness(
        levers=(
            LeverCovariateStatus(
                lever_id="traffic_reduction",
                label="Traffic reduction",
                ready=True,
                columns_present=("osm_road_count",),
                columns_missing=(),
                remediation="make pipelines.osm",
            ),
        ),
        all_ready=True,
        message=None,
        dataset_dir="/tmp/training",
        source="manifest",
    )
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch(
            "app.routers.scenarios.check_sensitivity_covariate_readiness",
            return_value=readiness,
        ):
            client = TestClient(app)
            response = client.get("/api/ml/scenarios/sensitivity/readiness")
        assert response.status_code == 200
        payload = response.json()
        assert payload["all_ready"] is True
        assert payload["levers"][0]["lever_id"] == "traffic_reduction"
    finally:
        app.dependency_overrides.clear()


def test_sensitivity_study_list_for_authenticated_user() -> None:
    sample = _sample_study_result().study
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with patch(
            "app.routers.scenarios.list_sensitivity_studies",
            return_value=[sample],
        ):
            client = TestClient(app)
            response = client.get("/api/ml/scenarios/sensitivity/studies")
        assert response.status_code == 200
        payload = response.json()
        assert len(payload["studies"]) == 1
        assert payload["studies"][0]["study_id"] == sample.study_id
        assert payload["studies"][0]["headline"] == sample.summary["headline"]
    finally:
        app.dependency_overrides.clear()
