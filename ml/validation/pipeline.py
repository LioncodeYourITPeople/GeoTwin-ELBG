"""Orchestrate LabGeo / EEA validation against downscaled outputs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from ml.downscaling.pipeline import run_downscaling_pipeline
from ml.downscaling.config import DownscaleConfig
from ml.validation.config import ValidationConfig
from ml.validation.pairing import pair_reference_to_predictions
from ml.validation.report import ValidationReportResult, write_validation_report


@dataclass
class ValidationPipelineResult:
    report: ValidationReportResult
    downscaling_dir: Path
    used_existing_artifacts: bool


def run_eea_validation(
    config: ValidationConfig | None = None,
    *,
    rebuild_downscaling: bool = False,
) -> ValidationPipelineResult:
    """Validate downscaled AQ against EEA reference measurements.

    Uses artifacts from ``downscaling_dir`` when present; otherwise builds them.
    """
    cfg = config or ValidationConfig()
    down_dir = Path(cfg.downscaling_dir)
    reference_path = down_dir / "eea_reference_measurements.parquet"
    predictions_path = down_dir / "neighbourhood_aq.parquet"
    used_existing = reference_path.is_file() and predictions_path.is_file()

    if rebuild_downscaling or not used_existing:
        run_downscaling_pipeline(
            DownscaleConfig(
                output_dir=down_dir,
                use_synthetic_covariates=cfg.use_synthetic_covariates,
            ),
        )
        used_existing = False

    reference = pd.read_parquet(reference_path)
    predictions = pd.read_parquet(predictions_path)
    pairs = pair_reference_to_predictions(
        reference,
        predictions,
        max_distance_km=cfg.max_pair_distance_km,
        time_tolerance_hours=cfg.time_tolerance_hours,
    )
    report = write_validation_report(
        pairs,
        config=cfg,
        extra_meta={
            "downscaling_dir": str(down_dir),
            "reference_path": reference_path.name,
            "predictions_path": predictions_path.name,
            "rebuild_downscaling": rebuild_downscaling or not used_existing,
        },
    )
    return ValidationPipelineResult(
        report=report,
        downscaling_dir=down_dir,
        used_existing_artifacts=used_existing and not rebuild_downscaling,
    )
