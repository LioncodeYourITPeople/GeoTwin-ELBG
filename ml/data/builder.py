"""Orchestrate unified training dataset construction."""

from __future__ import annotations

import logging

from ml.data.align import align_sources
from ml.data.async_bridge import run_async
from ml.data.clean import clean_frame
from ml.data.config import BuildResult, DatasetBuildConfig
from ml.data.export import export_dataset
from ml.data.features import engineer_features
from ml.data.labels import snapshot_label_columns
from ml.data.load_sources import load_all_sources
from ml.data.quality import QualityGateError, validate_quality
from ml.data.split import split_and_scale

logger = logging.getLogger(__name__)


class DatasetBuildError(RuntimeError):
    """Raised when the dataset cannot be built."""


def build_training_dataset(config: DatasetBuildConfig) -> BuildResult:
    """Build, clean, engineer, split, and export the unified training dataset."""
    try:
        return _build_training_dataset(config)
    except QualityGateError as exc:
        raise DatasetBuildError(str(exc)) from exc


def _build_training_dataset(config: DatasetBuildConfig) -> BuildResult:
    sources = run_async(load_all_sources(config))
    warnings = list(sources.warnings)
    source_row_counts = sources.source_row_counts

    if sources.pollution.empty:
        raise DatasetBuildError(
            "No air-quality observations available from TimescaleDB or Garage",
        )

    aligned = align_sources(
        sources.pollution,
        sources.weather,
        sources.satellite,
        sources.osm,
        sources.eurostat,
        config,
    )
    if aligned.empty:
        raise DatasetBuildError("Alignment produced an empty dataset")

    cleaned, clean_report = clean_frame(aligned, config)
    featured = engineer_features(cleaned, config)
    if featured.empty:
        raise DatasetBuildError("Feature engineering removed all rows")

    featured = snapshot_label_columns(featured)

    missing_targets = [
        col
        for col in config.target_columns
        if col not in featured.columns or featured[col].isna().all()
    ]
    if missing_targets:
        raise DatasetBuildError(
            f"Target columns missing or all-NaN: {', '.join(missing_targets)}",
        )

    splits = split_and_scale(featured, config)
    warnings.extend(validate_quality(featured, splits, config))

    if splits.train.empty:
        raise DatasetBuildError("Training split is empty after chronological split")

    manifest_path = export_dataset(
        splits,
        config,
        warnings=warnings,
        clean_report=clean_report,
        source_row_counts=source_row_counts,
    )

    logger.info(
        "Dataset exported to %s (train=%d, val=%d, test=%d)",
        config.output_dir,
        len(splits.train),
        len(splits.val),
        len(splits.test),
    )

    return BuildResult(
        train_rows=len(splits.train),
        val_rows=len(splits.val),
        test_rows=len(splits.test),
        output_dir=config.output_dir,
        manifest_path=manifest_path,
        warnings=warnings,
    )
