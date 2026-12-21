"""LSTM forecast inference for production serving."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from ml.inference.errors import ModelNotFoundError
from ml.inference.features import build_inference_windows, scale_features
from ml.explainability.lstm_shap import explain_lstm_windows
from ml.explainability.types import AttributionBundle
from ml.prediction.config import LstmConfig
from ml.prediction.export import _load_config, load_scripted_model
from ml.prediction.io import load_scaler
from ml.data.schema import PRIMARY_POLLUTANT_COLUMNS, TARGET_COLUMNS_DEFAULT
from ml.prediction.config import DatasetPaths

logger = logging.getLogger(__name__)

STEP_HOURS = 6


def freq_to_step_hours(freq: str | None, *, default: int = STEP_HOURS) -> int:
    """Parse a pandas-style frequency string (e.g. ``6h``) into step hours."""
    if not freq:
        logger.warning("Missing dataset freq; defaulting step_hours=%s", default)
        return default
    text = str(freq).strip().lower()
    if text.endswith("h"):
        try:
            hours = int(text[:-1])
        except ValueError:
            hours = 0
        if hours > 0:
            return hours
    logger.warning("Unrecognized dataset freq %r; defaulting step_hours=%s", freq, default)
    return default


def resolve_forecast_horizons(
    forecast_horizons_hours: tuple[int, ...],
    *,
    forecast_steps: int,
    step_hours: int = STEP_HOURS,
) -> tuple[tuple[int, ...], list[str]]:
    """Keep only horizons the exported LSTM can emit."""
    warnings: list[str] = []
    resolved: list[int] = []
    max_hours = forecast_steps * step_hours

    for horizon_hours in forecast_horizons_hours:
        step = horizon_hours // step_hours
        if step < 1:
            warnings.append(
                f"Skipping {horizon_hours}h horizon: minimum supported horizon is {step_hours}h",
            )
            continue
        if step > forecast_steps:
            warnings.append(
                f"Skipping {horizon_hours}h horizon: model supports up to {max_hours}h "
                f"(forecast_steps={forecast_steps})",
            )
            continue
        if horizon_hours not in resolved:
            resolved.append(horizon_hours)

    if not resolved and forecast_horizons_hours:
        resolved.append(max_hours)
        warnings.append(
            f"Requested horizons {list(forecast_horizons_hours)} exceed model capacity; "
            f"using {max_hours}h instead",
        )

    return tuple(sorted(resolved)), warnings


@dataclass(frozen=True, slots=True)
class ForecastPoint:
    pilot_case: str
    horizon_hours: int
    pm25: float | None
    no2: float | None
    pm10: float | None
    o3: float | None
    origin_at: datetime
    forecast_at: datetime
    longitude: float
    latitude: float
    municipality: str
    country_code: str

    def pollutant_value(self, name: str) -> float | None:
        return getattr(self, name, None)


@dataclass
class LstmForecastResult:
    model_dir: Path
    model_version: str
    forecasts: list[ForecastPoint] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    pilot_errors: dict[str, str] = field(default_factory=dict)
    attributions: dict[str, AttributionBundle] = field(default_factory=dict)


def _load_prediction_manifest(model_dir: Path) -> dict:
    manifest_path = model_dir / "prediction_manifest.json"
    if not manifest_path.exists():
        raise ModelNotFoundError(f"Missing prediction manifest: {manifest_path}")
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def _horizon_to_step(horizon_hours: int, *, step_hours: int = STEP_HOURS) -> int:
    step = horizon_hours // step_hours
    if step < 1:
        raise ValueError(f"horizon_hours must be >= {step_hours}")
    return step


def _step_to_datetime(origin: pd.Timestamp, step: int, *, step_hours: int = STEP_HOURS) -> datetime:
    ts = origin + timedelta(hours=step * step_hours)
    if isinstance(ts, pd.Timestamp):
        return ts.to_pydatetime()
    return ts


def _pilot_metadata(frame: pd.DataFrame, pilot_case: str) -> dict[str, str | float]:
    rows = frame[frame["pilot_case"] == pilot_case]
    if rows.empty:
        return {}
    row = rows.iloc[-1]
    return {
        "longitude": float(row.get("longitude", 0.0)),
        "latitude": float(row.get("latitude", 0.0)),
        "municipality": str(row.get("municipality", pilot_case)),
        "country_code": str(row.get("country_code", "GR")),
    }


def run_lstm_forecast(
    featured_frame: pd.DataFrame,
    *,
    model_dir: Path,
    dataset_dir: Path,
    forecast_horizons_hours: tuple[int, ...] = (48, 72),
) -> LstmForecastResult:
    """Run TorchScript LSTM inference on the latest window per pilot case."""
    model_dir = Path(model_dir)
    manifest = _load_prediction_manifest(model_dir)
    config = _load_config(model_dir, LstmConfig())
    feature_columns = tuple(manifest.get("feature_columns", ()))
    target_columns = tuple(manifest.get("target_columns", TARGET_COLUMNS_DEFAULT))
    if not feature_columns:
        raise ModelNotFoundError("prediction_manifest.json is missing feature_columns")

    step_hours = freq_to_step_hours(manifest.get("freq"))
    resolved_horizons, horizon_warnings = resolve_forecast_horizons(
        forecast_horizons_hours,
        forecast_steps=config.forecast_steps,
        step_hours=step_hours,
    )

    scaler = load_scaler(DatasetPaths.from_dir(dataset_dir))
    scaled = scale_features(featured_frame, feature_columns, scaler)
    window_diagnostics: list[str] = []
    windows = build_inference_windows(
        scaled,
        feature_columns=feature_columns,
        config=config,
        diagnostics=window_diagnostics,
    )

    result = LstmForecastResult(
        model_dir=model_dir,
        model_version=str(manifest.get("model_version", "unknown")),
    )
    result.warnings.extend(horizon_warnings)
    if windows.n_samples == 0:
        result.warnings.append("No inference windows could be built")
        result.warnings.extend(window_diagnostics)
        return result

    model = load_scripted_model(model_dir)
    model.eval()

    target_index = {name: idx for idx, name in enumerate(target_columns)}

    with torch.no_grad():
        features_tensor = torch.from_numpy(windows.features)
        predictions = model(features_tensor).numpy()

    for idx, pilot_case in enumerate(windows.pilot_cases):
        meta = _pilot_metadata(featured_frame, pilot_case)
        if not meta:
            result.pilot_errors[pilot_case] = "missing pilot metadata"
            continue

        origin = windows.observed_at[idx]
        origin_dt = origin.to_pydatetime() if hasattr(origin, "to_pydatetime") else origin

        for horizon_hours in resolved_horizons:
            try:
                step = _horizon_to_step(horizon_hours, step_hours=step_hours)
            except ValueError as exc:
                result.warnings.append(str(exc))
                continue
            if step > config.forecast_steps:
                result.warnings.append(
                    f"horizon {horizon_hours}h exceeds model forecast_steps={config.forecast_steps}",
                )
                continue

            step_idx = step - 1
            pollutant_values: dict[str, float | None] = {
                name: None for name in PRIMARY_POLLUTANT_COLUMNS
            }
            for name in target_columns:
                if name in target_index:
                    pollutant_values[name] = float(
                        predictions[idx, step_idx, target_index[name]],
                    )
            forecast_at = _step_to_datetime(origin, step, step_hours=step_hours)

            result.forecasts.append(
                ForecastPoint(
                    pilot_case=pilot_case,
                    horizon_hours=horizon_hours,
                    pm25=pollutant_values.get("pm25"),
                    no2=pollutant_values.get("no2"),
                    pm10=pollutant_values.get("pm10"),
                    o3=pollutant_values.get("o3"),
                    origin_at=origin_dt,
                    forecast_at=forecast_at,
                    longitude=float(meta["longitude"]),
                    latitude=float(meta["latitude"]),
                    municipality=str(meta["municipality"]),
                    country_code=str(meta["country_code"]),
                ),
            )

    logger.info(
        "LSTM forecast complete: %s points for %s pilot cases",
        len(result.forecasts),
        len(windows.pilot_cases),
    )

    explain_horizon = resolved_horizons[0] if resolved_horizons else step_hours * config.forecast_steps
    try:
        result.attributions = explain_lstm_windows(
            model_dir=model_dir,
            windows_features=windows.features,
            pilot_cases=list(windows.pilot_cases),
            feature_columns=feature_columns,
            target_columns=target_columns,
            target="pm25",
            horizon_hours=explain_horizon,
            step_hours=step_hours,
        )
    except Exception as exc:
        logger.warning("LSTM SHAP attributions unavailable: %s", exc)
        result.warnings.append(f"shap: {exc}")

    return result
