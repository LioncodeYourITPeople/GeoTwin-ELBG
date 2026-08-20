"""Configuration for model quality verification."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from geotwin_paths import (
    lstm_model_dir,
    ml_dir,
    random_forest_model_dir,
    training_dataset_dir,
)
from ml.ops.config import MlOpsSettings, get_mlops_settings
from ml.ops.models import MODEL_LSTM_FORECAST, MODEL_RANDOM_FOREST_RISK

SUPPORTED_MODELS: frozenset[str] = frozenset(
    {
        MODEL_LSTM_FORECAST,
        MODEL_RANDOM_FOREST_RISK,
    },
)


def default_model_dir(model_name: str) -> Path:
    if model_name == MODEL_LSTM_FORECAST:
        return lstm_model_dir()
    if model_name == MODEL_RANDOM_FOREST_RISK:
        return random_forest_model_dir()
    raise ValueError(f"Unsupported model for verification: {model_name}")


def is_tabular_classifier(model_name: str) -> bool:
    return model_name == MODEL_RANDOM_FOREST_RISK


@dataclass(frozen=True, slots=True)
class VerifyModelConfig:
    """Parameters controlling a model verification run."""

    model_name: str
    model_dir: Path | None = None
    dataset_dir: Path | None = None
    output_dir: Path | None = None
    use_fixtures: bool = False
    fail_on_warnings: bool = False
    promote_on_pass: bool = False
    promote_version: int | None = None
    skip_fairness: bool = False
    skip_stations: bool = False
    settings: MlOpsSettings = field(default_factory=get_mlops_settings)

    def resolve_model_dir(self) -> Path:
        return Path(self.model_dir) if self.model_dir is not None else default_model_dir(
            self.model_name,
        )

    def resolve_dataset_dir(self) -> Path:
        return (
            Path(self.dataset_dir)
            if self.dataset_dir is not None
            else training_dataset_dir()
        )

    def resolve_output_dir(self) -> Path:
        return Path(self.output_dir) if self.output_dir is not None else ml_dir() / "quality-reports"

    def effective_fail_on_warnings(self) -> bool:
        return self.fail_on_warnings or self.settings.fail_on_training_warnings
