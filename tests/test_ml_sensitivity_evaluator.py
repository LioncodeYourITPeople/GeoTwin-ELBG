"""Tests for sensitivity scenario evaluator."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd

from ml.sensitivity.evaluator import ScenarioEvaluator, _warn_missing_covariates
from ml.sensitivity.problem import default_sensitivity_problem
from ml.whatif.config import WhatIfConfig
from ml.whatif.interventions import ScenarioDefinition


def _minimal_config(tmp_path: Path) -> WhatIfConfig:
    lstm_dir = tmp_path / "lstm"
    rf_dir = tmp_path / "rf"
    lstm_dir.mkdir()
    rf_dir.mkdir()
    (lstm_dir / "model_scripted.pt").write_bytes(b"")
    (rf_dir / "model.joblib").write_bytes(b"")
    scenario = ScenarioDefinition(
        name="sensitivity-baseline",
        description="Baseline for sensitivity analysis",
        interventions=(),
    )
    return WhatIfConfig(
        scenario=scenario,
        pilot_cases=("nestos",),
        lstm_model_dir=lstm_dir,
        rf_model_dir=rf_dir,
        dataset_dir=tmp_path / "dataset",
    )


def test_warn_missing_covariates_lists_all_levers() -> None:
    frame = pd.DataFrame({"pm25": [1.0], "no2": [2.0]})
    warnings: list[str] = []
    _warn_missing_covariates(frame, warnings)
    assert len(warnings) == 1
    assert "Traffic reduction" in warnings[0]
    assert "Greening" in warnings[0]
    assert "Industrial activity reduction" in warnings[0]


def test_warn_missing_covariates_silent_when_covariates_present() -> None:
    frame = pd.DataFrame(
        {
            "pm25": [1.0],
            "osm_road_count": [10.0],
            "sat_ndvi_mean": [0.4],
            "sat_no2_mean": [0.02],
        },
    )
    warnings: list[str] = []
    _warn_missing_covariates(frame, warnings)
    assert warnings == []


@patch("ml.sensitivity.evaluator._lookback_steps", return_value=24)
@patch("ml.sensitivity.evaluator.run_risk_scoring")
@patch("ml.sensitivity.evaluator.run_lstm_forecast")
@patch("ml.sensitivity.evaluator.build_scenario_inference_frame")
def test_scenario_evaluator_uses_dataset_history_frame(
    mock_build_frame: MagicMock,
    mock_lstm: MagicMock,
    mock_risk: MagicMock,
    _mock_lookback: MagicMock,
    tmp_path: Path,
) -> None:
    frame = pd.DataFrame(
        {
            "pm25": [10.0, 11.0],
            "no2": [20.0, 21.0],
            "osm_road_count": [100.0, 100.0],
        },
    )
    mock_build_frame.return_value = (frame, ["Using training dataset history."])
    mock_lstm.return_value = MagicMock(warnings=[])
    mock_risk.return_value = MagicMock(warnings=[])

    config = _minimal_config(tmp_path)
    problem = default_sensitivity_problem()
    evaluator = ScenarioEvaluator(config, problem)

    mock_build_frame.assert_called_once()
    _, kwargs = mock_build_frame.call_args
    assert kwargs["lookback_steps"] == 24
    assert "training dataset" in evaluator.warnings[0].lower()
