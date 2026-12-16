"""Cached baseline evaluator for sensitivity analysis."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from ml.inference.errors import ModelNotFoundError
from ml.inference.features import build_scenario_inference_frame
from ml.inference.lstm import LstmForecastResult, run_lstm_forecast
from ml.inference.risk import RiskScoreResult, run_risk_scoring
from ml.whatif.config import WhatIfConfig
from ml.whatif.impacts import ImpactSummary, compute_impacts
from ml.whatif.perturb import apply_interventions
from ml.whatif.simulate import SimulationResult, _lookback_steps

from ml.sensitivity.covariates import covariate_warnings, assess_frame_covariates
from ml.sensitivity.problem import SensitivityProblem, interventions_from_values
from ml.sensitivity.types import SensitivityOutput

logger = logging.getLogger(__name__)


def _model_available(model_dir: Path, *, lstm: bool) -> bool:
    if lstm:
        return (model_dir / "model_scripted.pt").is_file()
    return (model_dir / "model.joblib").is_file()


def _mean(values: list[float]) -> float:
    return float(sum(values) / len(values))


def _mean_optional(values: list[float]) -> float | None:
    return _mean(values) if values else None


def _aggregate_impacts(impacts: list[ImpactSummary]) -> SensitivityOutput:
    if not impacts:
        return SensitivityOutput(
            delta_pm25=0.0,
            delta_no2=0.0,
            delta_pm25_pct=None,
            delta_no2_pct=None,
        )

    def _collect(name: str, *, pct: bool) -> list[float]:
        key = f"delta_{name}_pct" if pct else f"delta_{name}"
        collected: list[float] = []
        for item in impacts:
            value = getattr(item, key, None)
            if value is not None:
                collected.append(float(value))
        return collected

    pm25_values = [item.delta_pm25 for item in impacts]
    no2_values = [item.delta_no2 for item in impacts]
    pm25_pct = _collect("pm25", pct=True)
    no2_pct = _collect("no2", pct=True)

    pm25_pct_samples = tuple(pm25_pct) if len(pm25_pct) >= 2 else None
    pm25_abs_samples = tuple(pm25_values) if len(pm25_values) >= 2 else None

    return SensitivityOutput(
        delta_pm25=_mean(pm25_values),
        delta_no2=_mean(no2_values),
        delta_pm25_pct=_mean_optional(pm25_pct),
        delta_no2_pct=_mean_optional(no2_pct),
        delta_pm10=_mean([item.delta_pm10 for item in impacts]),
        delta_o3=_mean([item.delta_o3 for item in impacts]),
        delta_pm10_pct=_mean_optional(_collect("pm10", pct=True)),
        delta_o3_pct=_mean_optional(_collect("o3", pct=True)),
        pm25_pct_samples=pm25_pct_samples,
        pm25_abs_samples=pm25_abs_samples,
    )


def _warn_missing_covariates(frame: pd.DataFrame, warnings: list[str]) -> None:
    """Surface which policy levers cannot perturb the loaded feature frame."""
    warnings.extend(covariate_warnings(assess_frame_covariates(frame)))


class ScenarioEvaluator:
    """Black-box model evaluator with cached baseline inference."""

    def __init__(self, config: WhatIfConfig, problem: SensitivityProblem) -> None:
        self.config = config
        self.problem = problem
        self._baseline_frame: pd.DataFrame | None = None
        self._baseline_forecast: LstmForecastResult | None = None
        self._baseline_risk: RiskScoreResult | None = None
        self._warnings: list[str] = []
        self._initialize_baseline()

    def set_problem(self, problem: SensitivityProblem) -> None:
        """Replace the parameter space without reloading baseline inference."""
        self.problem = problem

    @property
    def warnings(self) -> list[str]:
        return list(self._warnings)

    def _initialize_baseline(self) -> None:
        if not _model_available(self.config.lstm_model_dir, lstm=True):
            raise ModelNotFoundError(
                f"LSTM model not found in {self.config.lstm_model_dir}",
            )
        if not _model_available(self.config.rf_model_dir, lstm=False):
            raise ModelNotFoundError(
                f"RF model not found in {self.config.rf_model_dir}",
            )

        inference_cfg = self.config.to_inference_config()
        lookback_steps = _lookback_steps(self.config.lstm_model_dir)
        self._baseline_frame, frame_warnings = build_scenario_inference_frame(
            inference_cfg,
            lookback_steps=lookback_steps,
        )
        self._warnings.extend(frame_warnings)
        _warn_missing_covariates(self._baseline_frame, self._warnings)
        self._baseline_forecast = run_lstm_forecast(
            self._baseline_frame,
            model_dir=self.config.lstm_model_dir,
            dataset_dir=self.config.dataset_dir,
            forecast_horizons_hours=self.config.forecast_horizons_hours,
        )
        self._baseline_risk = run_risk_scoring(
            self._baseline_frame,
            model_dir=self.config.rf_model_dir,
            dataset_dir=self.config.dataset_dir,
            risk_config=self.config.risk_config,
        )
        self._warnings.extend(self._baseline_forecast.warnings)
        self._warnings.extend(self._baseline_risk.warnings)

    def evaluate(self, param_values: dict[str, float]) -> SensitivityOutput:
        """Evaluate scenario impacts for the given parameter values."""
        assert self._baseline_frame is not None
        assert self._baseline_forecast is not None
        assert self._baseline_risk is not None

        interventions = interventions_from_values(self.problem, param_values)
        scenario_frame, _perturb_warnings = apply_interventions(self._baseline_frame, interventions)

        scenario_forecast = run_lstm_forecast(
            scenario_frame,
            model_dir=self.config.lstm_model_dir,
            dataset_dir=self.config.dataset_dir,
            forecast_horizons_hours=self.config.forecast_horizons_hours,
        )
        scenario_risk = run_risk_scoring(
            scenario_frame,
            model_dir=self.config.rf_model_dir,
            dataset_dir=self.config.dataset_dir,
            risk_config=self.config.risk_config,
        )
        self._warnings.extend(scenario_forecast.warnings)
        self._warnings.extend(scenario_risk.warnings)

        simulation = SimulationResult(
            baseline_frame=self._baseline_frame,
            scenario_frame=scenario_frame,
            baseline_forecast=self._baseline_forecast,
            scenario_forecast=scenario_forecast,
            baseline_risk=self._baseline_risk,
            scenario_risk=scenario_risk,
            perturbation={},
        )
        impacts = compute_impacts(
            simulation,
            forecast_horizons_hours=self.config.forecast_horizons_hours,
        )
        return _aggregate_impacts(impacts)

    def evaluate_scalar(self, param_values: dict[str, float]) -> float:
        output = self.evaluate(param_values)
        return output.metric_value(self.problem.output_metric)

    def evaluate_batch(self, samples: np.ndarray) -> np.ndarray:
        """Evaluate a 2D sample matrix (rows = samples, cols = parameters)."""
        results = np.zeros(samples.shape[0], dtype=float)
        baseline_values = {
            param.name: param.baseline_value for param in self.problem.parameters
        }
        for index, row in enumerate(samples):
            values = dict(baseline_values)
            for param_index, param in enumerate(self.problem.parameters):
                values[param.name] = float(row[param_index])
            results[index] = self.evaluate_scalar(values)
        return results
