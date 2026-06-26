"""Configuration for production ML inference."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

from geotwin_paths import lstm_model_dir, random_forest_model_dir, training_dataset_dir
from ml.data.config import DatasetBuildConfig, default_date_range
from ml.forest.risk import RiskLabelConfig, RiskThresholds

InferenceMode = Literal["full", "lstm", "rf"]


@dataclass(frozen=True, slots=True)
class InferenceConfig:
    """Parameters for a single inference pipeline run."""

    mode: InferenceMode = "full"
    lstm_model_dir: Path = field(default_factory=lstm_model_dir)
    rf_model_dir: Path = field(default_factory=random_forest_model_dir)
    dataset_dir: Path = field(default_factory=training_dataset_dir)
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski")
    forecast_horizons_hours: tuple[int, ...] = (48, 72)
    publish: bool = False
    check_alerts: bool = True
    alert_dedup_hours: int = 6
    history_days: int = 90
    risk_config: RiskLabelConfig = field(default_factory=RiskLabelConfig)

    def dataset_build_config(self) -> DatasetBuildConfig:
        end = datetime.now(UTC)
        start = end - timedelta(days=self.history_days)
        return DatasetBuildConfig(
            start=start,
            end=end,
            output_dir=self.dataset_dir,
            pilot_cases=self.pilot_cases,
        )

    @classmethod
    def from_defaults(
        cls,
        *,
        mode: InferenceMode = "full",
        publish: bool = False,
        pilot_cases: tuple[str, ...] | None = None,
    ) -> InferenceConfig:
        return cls(
            mode=mode,
            publish=publish,
            pilot_cases=pilot_cases or ("nestos", "sandanski"),
        )


def default_inference_date_range() -> tuple[datetime, datetime]:
    return default_date_range()
