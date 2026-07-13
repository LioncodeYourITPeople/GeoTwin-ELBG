"""Tests for data health reporting."""

from __future__ import annotations

from dataclasses import replace
from unittest.mock import patch

from ml.data_health import build_data_health_report
from ml.whatif.readiness import ScenarioReadiness


def _ready_readiness(**overrides) -> ScenarioReadiness:
    base = ScenarioReadiness(
        lstm_ready=True,
        random_forest_ready=True,
        dataset_ready=True,
        lstm_model_dir="/models/lstm",
        rf_model_dir="/models/rf",
        dataset_dir="/data",
        dataset_train_rows=500,
        lookback_steps=24,
        live_rows_per_pilot={"nestos": 40, "sandanski": 40},
        dataset_rows_per_pilot={"nestos": 200, "sandanski": 200},
        live_inference_checked=True,
        ready=True,
        message=None,
    )
    return replace(base, **overrides)


def test_build_data_health_report_healthy() -> None:
    report = build_data_health_report(
        readiness=_ready_readiness(),
        aq_counts_by_pilot={"nestos": 200, "sandanski": 180},
        pilot_cases=("nestos", "sandanski"),
    )
    assert report.overall == "healthy"
    assert report.scenario_ready is True
    assert all(check.status == "ok" for check in report.checks)


def test_build_data_health_report_missing_aq_is_unhealthy() -> None:
    report = build_data_health_report(
        readiness=_ready_readiness(
            live_rows_per_pilot={"nestos": 0, "sandanski": 0},
            dataset_rows_per_pilot={"nestos": 200, "sandanski": 200},
            ready=True,
        ),
        aq_counts_by_pilot={"nestos": 0, "sandanski": 0},
        pilot_cases=("nestos", "sandanski"),
    )
    historized = next(check for check in report.checks if check.id == "historized_air_quality")
    assert historized.status == "critical"
    assert report.overall == "unhealthy"
    assert any(action.id == "backfill-cams" for action in historized.actions)


def test_build_data_health_report_live_fallback_warning() -> None:
    report = build_data_health_report(
        readiness=_ready_readiness(
            live_rows_per_pilot={"nestos": 5, "sandanski": 5},
            ready=True,
        ),
        aq_counts_by_pilot={"nestos": 120, "sandanski": 120},
        pilot_cases=("nestos", "sandanski"),
    )
    lookback = next(check for check in report.checks if check.id == "lstm_lookback")
    assert lookback.status == "warning"
    assert report.overall == "degraded"


def test_build_data_health_report_quick_check_ok_when_dataset_sufficient() -> None:
    report = build_data_health_report(
        readiness=_ready_readiness(
            live_rows_per_pilot={},
            live_inference_checked=False,
            ready=True,
        ),
        aq_counts_by_pilot={"nestos": 120, "sandanski": 120},
        pilot_cases=("nestos", "sandanski"),
    )
    lookback = next(check for check in report.checks if check.id == "lstm_lookback")
    assert lookback.status == "ok"
    assert report.overall == "healthy"


@patch("ml.data_health.check_scenario_readiness")
def test_build_data_health_report_defaults(mock_readiness) -> None:
    mock_readiness.return_value = _ready_readiness()
    report = build_data_health_report(aq_counts_by_pilot={"nestos": 100})
    assert report.pilot_cases
    mock_readiness.assert_called_once()
