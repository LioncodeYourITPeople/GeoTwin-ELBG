"""Model and dataset readiness checks for what-if scenarios."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from geotwin_paths import lstm_model_dir, random_forest_model_dir, training_dataset_dir
from ml.whatif.simulate import _model_available


@dataclass(frozen=True, slots=True)
class ScenarioReadiness:
    lstm_ready: bool
    random_forest_ready: bool
    dataset_ready: bool
    lstm_model_dir: str
    rf_model_dir: str
    dataset_dir: str
    dataset_train_rows: int | None
    ready: bool
    message: str | None


def _dataset_train_rows(dataset_dir: Path) -> int | None:
    train_path = dataset_dir / "train.parquet"
    if not train_path.is_file():
        return None
    try:
        import pandas as pd

        return len(pd.read_parquet(train_path))
    except Exception:
        return None


def check_scenario_readiness(
    *,
    lstm_dir: Path | None = None,
    rf_dir: Path | None = None,
    dataset_dir: Path | None = None,
) -> ScenarioReadiness:
    lstm_path = lstm_dir or lstm_model_dir()
    rf_path = rf_dir or random_forest_model_dir()
    ds_path = dataset_dir or training_dataset_dir()

    lstm_ready = _model_available(lstm_path, lstm=True)
    rf_ready = _model_available(rf_path, lstm=False)
    train_rows = _dataset_train_rows(Path(ds_path))
    dataset_ready = train_rows is not None and train_rows > 0

    message: str | None = None
    if not lstm_ready:
        message = "LSTM model artifact missing. Run `make ml.train`."
    elif not rf_ready:
        message = "Random Forest model artifact missing. Run `make ml.train`."
    elif not dataset_ready:
        message = "Training dataset missing or empty. Run `make ml.dataset`."

    return ScenarioReadiness(
        lstm_ready=lstm_ready,
        random_forest_ready=rf_ready,
        dataset_ready=dataset_ready,
        lstm_model_dir=str(lstm_path),
        rf_model_dir=str(rf_path),
        dataset_dir=str(ds_path),
        dataset_train_rows=train_rows,
        ready=lstm_ready and rf_ready and dataset_ready,
        message=message,
    )
