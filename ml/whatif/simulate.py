"""Run baseline vs scenario model inference."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from ml.inference.errors import ModelNotFoundError
from ml.inference.features import build_scenario_inference_frame
from ml.inference.lstm import LstmForecastResult, run_lstm_forecast
from ml.inference.risk import RiskScoreResult, run_risk_scoring
from ml.prediction.config import LstmConfig
from ml.prediction.export import _load_config
from ml.whatif.config import WhatIfConfig
from ml.whatif.perturb import apply_interventions, perturbation_summary

logger = logging.getLogger(__name__)


@dataclass
class SimulationResult:
    baseline_frame: pd.DataFrame
    scenario_frame: pd.DataFrame
    baseline_forecast: LstmForecastResult
    scenario_forecast: LstmForecastResult
    baseline_risk: RiskScoreResult
    scenario_risk: RiskScoreResult
    perturbation: dict
    warnings: list[str] = field(default_factory=list)


def _model_available(model_dir, *, lstm: bool) -> bool:
    from pathlib import Path

    model_dir = Path(model_dir)
    if lstm:
        return (model_dir / "model_scripted.pt").is_file()
    return (model_dir / "model.joblib").is_file()


def _lookback_steps(model_dir) -> int:
    return _load_config(Path(model_dir), LstmConfig()).lookback_steps


def run_simulation(config: WhatIfConfig) -> SimulationResult:
    """Load baseline data, apply interventions, and run LSTM + RF on both."""
    inference_cfg = config.to_inference_config()
    lookback_steps = _lookback_steps(config.lstm_model_dir)
    baseline_frame, frame_warnings = build_scenario_inference_frame(
        inference_cfg,
        lookback_steps=lookback_steps,
    )
    scenario_frame, perturb_warnings = apply_interventions(
        baseline_frame,
        config.scenario.interventions,
    )

    warnings: list[str] = list(frame_warnings)
    warnings.extend(perturb_warnings)
    if not _model_available(config.lstm_model_dir, lstm=True):
        raise ModelNotFoundError(f"LSTM model not found in {config.lstm_model_dir}")
    if not _model_available(config.rf_model_dir, lstm=False):
        raise ModelNotFoundError(f"RF model not found in {config.rf_model_dir}")

    baseline_forecast = run_lstm_forecast(
        baseline_frame,
        model_dir=config.lstm_model_dir,
        dataset_dir=config.dataset_dir,
        forecast_horizons_hours=config.forecast_horizons_hours,
    )
    scenario_forecast = run_lstm_forecast(
        scenario_frame,
        model_dir=config.lstm_model_dir,
        dataset_dir=config.dataset_dir,
        forecast_horizons_hours=config.forecast_horizons_hours,
    )
    warnings.extend(baseline_forecast.warnings)
    warnings.extend(scenario_forecast.warnings)

    baseline_risk = run_risk_scoring(
        baseline_frame,
        model_dir=config.rf_model_dir,
        dataset_dir=config.dataset_dir,
        risk_config=config.risk_config,
    )
    scenario_risk = run_risk_scoring(
        scenario_frame,
        model_dir=config.rf_model_dir,
        dataset_dir=config.dataset_dir,
        risk_config=config.risk_config,
    )
    warnings.extend(baseline_risk.warnings)
    warnings.extend(scenario_risk.warnings)

    perturbation = perturbation_summary(
        baseline_frame,
        scenario_frame,
        config.scenario.interventions,
    )

    logger.info(
        "Simulation complete for scenario=%s: %s forecast points, %s risk scores",
        config.scenario.name,
        len(scenario_forecast.forecasts),
        len(scenario_risk.scores),
    )
    return SimulationResult(
        baseline_frame=baseline_frame,
        scenario_frame=scenario_frame,
        baseline_forecast=baseline_forecast,
        scenario_forecast=scenario_forecast,
        baseline_risk=baseline_risk,
        scenario_risk=scenario_risk,
        perturbation=perturbation,
        warnings=warnings,
    )
