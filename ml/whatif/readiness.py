"""Model and dataset readiness checks for what-if scenarios."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from geotwin_paths import lstm_model_dir, random_forest_model_dir, training_dataset_dir
from ml.inference.config import InferenceConfig
from ml.inference.errors import InsufficientDataError
from ml.inference.features import (
    load_dataset_history_frame,
    pilot_row_counts,
)
from ml.prediction.config import LstmConfig
from ml.prediction.export import _load_config
from ml.whatif.simulate import _model_available

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ScenarioReadiness:
    lstm_ready: bool
    random_forest_ready: bool
    dataset_ready: bool
    lstm_model_dir: str
    rf_model_dir: str
    dataset_dir: str
    dataset_train_rows: int | None
    lookback_steps: int
    live_rows_per_pilot: dict[str, int]
    dataset_rows_per_pilot: dict[str, int]
    live_inference_checked: bool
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


def _lookback_steps(lstm_path: Path) -> int:
    try:
        return _load_config(lstm_path, LstmConfig()).lookback_steps
    except Exception:
        logger.exception("Failed to read LSTM lookback_steps from %s", lstm_path)
        return 24


def _live_rows_per_pilot(dataset_dir: Path) -> dict[str, int]:
    from ml.inference.features import build_inference_frame

    config = InferenceConfig(dataset_dir=dataset_dir)
    try:
        frame = build_inference_frame(config)
    except InsufficientDataError:
        return {}
    except Exception:
        logger.exception("Failed to build live inference frame for readiness check")
        return {}
    return pilot_row_counts(frame)


def _dataset_rows_per_pilot_fast(dataset_dir: Path, pilot_cases: tuple[str, ...]) -> dict[str, int]:
    """Fast per-pilot row counts from parquet splits (health check only)."""
    try:
        import pandas as pd
    except ImportError:
        return {}

    counts = {pilot: 0 for pilot in pilot_cases}
    for filename in ("train.parquet", "val.parquet", "test.parquet"):
        path = dataset_dir / filename
        if not path.is_file():
            continue
        try:
            frame = pd.read_parquet(path, columns=["pilot_case"])
        except Exception:
            frame = pd.read_parquet(path)
        if "pilot_case" not in frame.columns:
            continue
        for pilot, count in frame["pilot_case"].astype(str).value_counts().items():
            if pilot in counts:
                counts[pilot] += int(count)
    return counts


def _dataset_rows_per_pilot(dataset_dir: Path, *, min_rows_per_pilot: int = 0) -> dict[str, int]:
    config = InferenceConfig(dataset_dir=dataset_dir)
    try:
        frame, _ = load_dataset_history_frame(
            config,
            min_rows_per_pilot=min_rows_per_pilot,
        )
        return pilot_row_counts(frame)
    except Exception:
        logger.exception("Failed to load dataset history frame for readiness check")
        return {}


def _pilot_has_lookback(counts: dict[str, int], pilot_cases: tuple[str, ...], lookback_steps: int) -> bool:
    return bool(pilot_cases) and all(counts.get(pilot, 0) >= lookback_steps for pilot in pilot_cases)


def _row_summary(counts: dict[str, int], pilot_cases: tuple[str, ...]) -> str:
    return ", ".join(f"{pilot}={counts.get(pilot, 0)}" for pilot in pilot_cases)


def _coverage_message(
    *,
    lookback_steps: int,
    live_rows: dict[str, int],
    dataset_rows: dict[str, int],
    pilot_cases: tuple[str, ...],
) -> str | None:
    live_ok = _pilot_has_lookback(live_rows, pilot_cases, lookback_steps)
    dataset_ok = _pilot_has_lookback(dataset_rows, pilot_cases, lookback_steps)

    if live_ok:
        return None

    live_summary = _row_summary(live_rows, pilot_cases)
    dataset_summary = _row_summary(dataset_rows, pilot_cases)
    cams_hint = (
        "Static backfill (EEA/OSM/Eurostat layers) does not create AirQualityObserved "
        "time series — run CAMS backfill (`python3 -m pipelines.backfill --sources cams`) "
        "for historized pollution, then `make ml.build-dataset`."
    )

    if dataset_ok:
        return (
            f"Live inference lacks LSTM lookback ({lookback_steps} aligned 6-hourly rows per pilot). "
            f"Live frame: {live_summary}. Scenarios will fall back to training dataset history "
            f"({dataset_summary}). {cams_hint}"
        )

    return (
        f"LSTM needs {lookback_steps} aligned 6-hourly rows per pilot. "
        f"Live inference frame: {live_summary}. "
        f"Training dataset fallback: {dataset_summary}. {cams_hint}"
    )


def check_scenario_readiness(
    *,
    lstm_dir: Path | None = None,
    rf_dir: Path | None = None,
    dataset_dir: Path | None = None,
    skip_live_inference: bool = False,
) -> ScenarioReadiness:
    lstm_path = lstm_dir or lstm_model_dir()
    rf_path = rf_dir or random_forest_model_dir()
    ds_path = dataset_dir or training_dataset_dir()

    lstm_ready = _model_available(lstm_path, lstm=True)
    rf_ready = _model_available(rf_path, lstm=False)
    train_rows = _dataset_train_rows(Path(ds_path))
    dataset_ready = train_rows is not None and train_rows > 0
    lookback_steps = _lookback_steps(Path(lstm_path)) if lstm_ready else 24
    if skip_live_inference:
        live_rows: dict[str, int] = {}
    elif dataset_ready:
        live_rows = _live_rows_per_pilot(Path(ds_path))
    else:
        live_rows = {}
    if dataset_ready:
        if skip_live_inference:
            pilot_cases_for_counts = InferenceConfig(dataset_dir=ds_path).pilot_cases
            dataset_rows = _dataset_rows_per_pilot_fast(Path(ds_path), pilot_cases_for_counts)
        else:
            dataset_rows = _dataset_rows_per_pilot(
                Path(ds_path),
                min_rows_per_pilot=lookback_steps,
            )
    else:
        dataset_rows = {}
    pilot_cases = InferenceConfig(dataset_dir=ds_path).pilot_cases

    message: str | None = None
    if not lstm_ready:
        message = "LSTM model artifact missing. Run `make ml.train`."
    elif not rf_ready:
        message = "Random Forest model artifact missing. Run `make ml.train`."
    elif not dataset_ready:
        message = "Training dataset missing or empty. Run `make ml.build-dataset`."
    elif skip_live_inference:
        if _pilot_has_lookback(dataset_rows, pilot_cases, lookback_steps):
            message = None
        else:
            message = (
                f"Training dataset lacks LSTM lookback ({lookback_steps} aligned rows per pilot). "
                f"Counts: {_row_summary(dataset_rows, pilot_cases)}."
            )
    else:
        message = _coverage_message(
            lookback_steps=lookback_steps,
            live_rows=live_rows,
            dataset_rows=dataset_rows,
            pilot_cases=pilot_cases,
        )

    artifacts_ready = lstm_ready and rf_ready and dataset_ready
    lstm_data_ready = _pilot_has_lookback(live_rows, pilot_cases, lookback_steps) or _pilot_has_lookback(
        dataset_rows,
        pilot_cases,
        lookback_steps,
    )

    return ScenarioReadiness(
        lstm_ready=lstm_ready,
        random_forest_ready=rf_ready,
        dataset_ready=dataset_ready,
        lstm_model_dir=str(lstm_path),
        rf_model_dir=str(rf_path),
        dataset_dir=str(ds_path),
        dataset_train_rows=train_rows,
        lookback_steps=lookback_steps,
        live_rows_per_pilot=live_rows,
        dataset_rows_per_pilot=dataset_rows,
        live_inference_checked=not skip_live_inference,
        ready=artifacts_ready and lstm_data_ready,
        message=message,
    )
