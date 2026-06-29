"""Configuration for what-if scenario simulation."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from geotwin_paths import lstm_model_dir, random_forest_model_dir, training_dataset_dir
from ml.forest.risk import RiskLabelConfig
from ml.inference.config import InferenceConfig
from ml.whatif.interventions import ScenarioDefinition


@dataclass(frozen=True, slots=True)
class WhatIfConfig:
    """Parameters for a single what-if scenario pipeline run."""

    scenario: ScenarioDefinition
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski")
    forecast_horizons_hours: tuple[int, ...] = (48, 72)
    lstm_model_dir: Path = field(default_factory=lstm_model_dir)
    rf_model_dir: Path = field(default_factory=random_forest_model_dir)
    dataset_dir: Path = field(default_factory=training_dataset_dir)
    history_days: int = 90
    risk_config: RiskLabelConfig = field(default_factory=RiskLabelConfig)

    def to_inference_config(self) -> InferenceConfig:
        """Build an InferenceConfig for loading live feature data."""
        return InferenceConfig(
            mode="full",
            lstm_model_dir=self.lstm_model_dir,
            rf_model_dir=self.rf_model_dir,
            dataset_dir=self.dataset_dir,
            pilot_cases=self.pilot_cases,
            forecast_horizons_hours=self.forecast_horizons_hours,
            publish=False,
            check_alerts=False,
            history_days=self.history_days,
            risk_config=self.risk_config,
        )
