"""Configuration for LSTM pollution forecasting."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class LstmConfig:
    """Hyperparameters and sequence geometry for the encoder-decoder LSTM."""

    lookback_steps: int = 24
    forecast_steps: int = 12
    eval_horizons: tuple[int, ...] = (8, 12)
    encoder_layers: int = 2
    decoder_layers: int = 2
    hidden_units: int = 128
    dropout: float = 0.2
    teacher_forcing: float = 0.5
    learning_rate: float = 1e-3
    batch_size: int = 32
    max_epochs: int = 100
    patience: int = 10
    seed: int = 42
    min_train_windows: int = 50
    feature_nan_threshold: float = 0.5

    def __post_init__(self) -> None:
        if self.lookback_steps < 1:
            raise ValueError("lookback_steps must be >= 1")
        if self.forecast_steps < 1:
            raise ValueError("forecast_steps must be >= 1")
        if not self.eval_horizons:
            raise ValueError("eval_horizons must not be empty")
        valid_horizons = tuple(
            h for h in self.eval_horizons if 1 <= h <= self.forecast_steps
        )
        if not valid_horizons:
            raise ValueError("eval_horizons must be within 1..forecast_steps")
        if valid_horizons != self.eval_horizons:
            object.__setattr__(self, "eval_horizons", valid_horizons)
        if not 0.0 <= self.teacher_forcing <= 1.0:
            raise ValueError("teacher_forcing must be in [0, 1]")


@dataclass(frozen=True, slots=True)
class TuneConfig:
    """Grid search space for hyperparameter tuning."""

    encoder_layers: tuple[int, ...] = (1, 2, 3)
    decoder_layers: tuple[int, ...] = (1, 2)
    hidden_units: tuple[int, ...] = (64, 128, 256)
    learning_rates: tuple[float, ...] = (1e-4, 5e-4, 1e-3)
    max_epochs: int = 50
    patience: int = 8


@dataclass(frozen=True, slots=True)
class DatasetPaths:
    """Resolved paths to training dataset artifacts."""

    dataset_dir: Path
    train_path: Path
    val_path: Path
    test_path: Path
    manifest_path: Path
    scaler_path: Path

    @classmethod
    def from_dir(cls, dataset_dir: Path) -> DatasetPaths:
        dataset_dir = Path(dataset_dir)
        return cls(
            dataset_dir=dataset_dir,
            train_path=dataset_dir / "train.parquet",
            val_path=dataset_dir / "val.parquet",
            test_path=dataset_dir / "test.parquet",
            manifest_path=dataset_dir / "dataset_manifest.json",
            scaler_path=dataset_dir / "scaler.joblib",
        )


@dataclass
class TrainResult:
    """Output of a completed training run."""

    output_dir: Path
    best_checkpoint: Path
    epochs_run: int
    best_val_rmse: float
    warnings: list[str] = field(default_factory=list)
