"""Orchestrate neighbourhood downscaling build → train → apply."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from ml.downscaling.apply import downscale_to_grid, grid_to_geojson
from ml.downscaling.config import DownscaleConfig
from ml.downscaling.features import FEATURE_COLUMNS, attach_covariates
from ml.downscaling.grid import build_neighbourhood_grid
from ml.downscaling.model import train_residual_models
from ml.downscaling.reference import require_live_eea_measurements, synthetic_eea_measurements
from ml.ops.lineage import git_commit


@dataclass
class DownscalePipelineResult:
    output_dir: Path
    model_path: Path
    grid_path: Path
    predictions_path: Path
    geojson_path: Path
    reference_path: Path
    manifest_path: Path
    n_cells: int
    n_training_rows: int
    metrics: dict


def run_downscaling_pipeline(config: DownscaleConfig | None = None) -> DownscalePipelineResult:
    """Build grid covariates, train residual models on EEA refs, apply."""
    cfg = config or DownscaleConfig()
    output_dir = Path(cfg.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    grid = build_neighbourhood_grid(cfg.pilot_cases, grid_deg=cfg.grid_deg)
    featured_grid = attach_covariates(grid, use_synthetic=cfg.use_synthetic_covariates)
    grid_path = output_dir / "neighbourhood_grid.parquet"
    featured_grid.to_parquet(grid_path, index=False)

    if cfg.use_synthetic_covariates:
        reference = synthetic_eea_measurements(seed=cfg.random_seed)
    else:
        reference = require_live_eea_measurements()

    # Attach the same covariates at station points for training.
    station_points = reference.drop_duplicates(subset=["station_id"])[
        ["station_id", "pilot_case", "municipality", "longitude", "latitude"]
    ].copy()
    station_points["cell_id"] = station_points["station_id"]
    station_points["west"] = station_points["longitude"] - cfg.grid_deg / 2
    station_points["south"] = station_points["latitude"] - cfg.grid_deg / 2
    station_points["east"] = station_points["longitude"] + cfg.grid_deg / 2
    station_points["north"] = station_points["latitude"] + cfg.grid_deg / 2
    station_featured = attach_covariates(
        station_points,
        use_synthetic=cfg.use_synthetic_covariates,
    )

    training = reference.merge(
        station_featured[list(FEATURE_COLUMNS) + ["station_id"]],
        on="station_id",
        how="left",
    )
    if "cams_baseline" in training.columns:
        training = training.dropna(subset=["cams_baseline"]).copy()
    if len(training) < cfg.min_training_rows:
        raise ValueError(
            f"Need at least {cfg.min_training_rows} training rows, got {len(training)}",
        )

    reference_path = output_dir / "eea_reference_measurements.parquet"
    training.to_parquet(reference_path, index=False)

    model_result = train_residual_models(
        training,
        feature_columns=FEATURE_COLUMNS,
        pollutants=cfg.pollutants,
        output_dir=output_dir,
        random_seed=cfg.random_seed,
    )

    observation_times = sorted(pd.to_datetime(training["observed_at"], utc=True).unique())
    # Cap apply timestamps to keep artifacts bounded while covering the training window.
    if len(observation_times) > 48:
        step = max(1, len(observation_times) // 48)
        observation_times = observation_times[::step]
    stamps = [ts.to_pydatetime() for ts in observation_times]

    predictions = downscale_to_grid(
        model_path=model_result.model_path,
        pilot_cases=cfg.pilot_cases,
        grid_deg=cfg.grid_deg,
        pollutants=cfg.pollutants,
        observation_times=stamps,
        hour_index=12,
        use_synthetic_covariates=cfg.use_synthetic_covariates,
    )
    predictions_path = output_dir / "neighbourhood_aq.parquet"
    predictions.to_parquet(predictions_path, index=False)

    geojson_path = output_dir / "neighbourhood_pm25.geojson"
    geojson_by_pollutant: dict[str, str] = {}
    for pollutant in cfg.pollutants:
        path = output_dir / f"neighbourhood_{pollutant}.geojson"
        path.write_text(
            json.dumps(grid_to_geojson(predictions, pollutant=pollutant), indent=2),
            encoding="utf-8",
        )
        geojson_by_pollutant[pollutant] = path.name
    geojson_path = output_dir / geojson_by_pollutant.get("pm25", next(iter(geojson_by_pollutant.values()), "neighbourhood_pm25.geojson"))

    covariate_note = (
        "synthetic DEM/OSM/Sentinel proxies (offline CI)"
        if cfg.use_synthetic_covariates
        else "live DEM/OSM/Sentinel/land-use covariates"
    )
    manifest = {
        "created_at": datetime.now(UTC).isoformat(),
        "git_commit": git_commit(),
        "config": {
            "pilot_cases": list(cfg.pilot_cases),
            "grid_deg": cfg.grid_deg,
            "pollutants": list(cfg.pollutants),
            "use_synthetic_covariates": cfg.use_synthetic_covariates,
            "feature_columns": list(FEATURE_COLUMNS),
        },
        "n_cells": int(len(featured_grid)),
        "n_training_rows": model_result.n_training_rows,
        "metrics": model_result.metrics,
        "artifacts": {
            "grid": grid_path.name,
            "model": model_result.model_path.name,
            "predictions": predictions_path.name,
            "geojson": geojson_path.name,
            "geojson_by_pollutant": geojson_by_pollutant,
            "reference": reference_path.name,
        },
        "notes": (
            "Statistical residual downscaler: CAMS pilot baseline + neighbourhood "
            f"covariates ({covariate_note}). "
            "LabGeo validation uses eea_reference_measurements.parquet."
        ),
    }
    manifest_path = output_dir / "downscaling_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return DownscalePipelineResult(
        output_dir=output_dir,
        model_path=model_result.model_path,
        grid_path=grid_path,
        predictions_path=predictions_path,
        geojson_path=geojson_path,
        reference_path=reference_path,
        manifest_path=manifest_path,
        n_cells=int(len(featured_grid)),
        n_training_rows=model_result.n_training_rows,
        metrics=model_result.metrics,
    )
