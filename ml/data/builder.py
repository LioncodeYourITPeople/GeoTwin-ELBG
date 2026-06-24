"""Orchestrate unified training dataset construction."""

from __future__ import annotations

import logging

import pandas as pd

from ml.data.align import align_sources
from ml.data.clean import clean_frame
from ml.data.config import BuildResult, DatasetBuildConfig
from ml.data.export import export_dataset
from ml.data.features import engineer_features
from ml.data.sources import (
    load_air_quality,
    load_eurostat_features,
    load_meteorology,
    load_osm_features,
    load_satellite_layers,
)
from ml.data.split import split_and_scale

logger = logging.getLogger(__name__)


class DatasetBuildError(RuntimeError):
    """Raised when the dataset cannot be built."""


def build_training_dataset(config: DatasetBuildConfig) -> BuildResult:
    """Build, clean, engineer, split, and export the unified training dataset."""
    warnings: list[str] = []
    source_row_counts: dict[str, int] = {}

    pollution, aq_warnings = load_air_quality(config)
    warnings.extend(aq_warnings)
    source_row_counts["air_quality"] = len(pollution)

    if pollution.empty:
        raise DatasetBuildError(
            "No air-quality observations available from TimescaleDB or Garage",
        )

    weather, met_warnings = load_meteorology(pollution, config)
    warnings.extend(met_warnings)
    source_row_counts["meteorology"] = len(weather)

    satellite, sat_warnings = load_satellite_layers(config)
    warnings.extend(sat_warnings)
    source_row_counts["satellite"] = len(satellite)

    osm, osm_warnings = load_osm_features(config)
    warnings.extend(osm_warnings)
    source_row_counts["osm"] = len(osm)

    eurostat, euro_warnings = load_eurostat_features(config)
    warnings.extend(euro_warnings)
    source_row_counts["eurostat"] = len(eurostat)

    aligned = align_sources(pollution, weather, satellite, osm, eurostat, config)
    if aligned.empty:
        raise DatasetBuildError("Alignment produced an empty dataset")

    cleaned, clean_report = clean_frame(aligned, config)
    featured = engineer_features(cleaned, config)
    if featured.empty:
        raise DatasetBuildError("Feature engineering removed all rows")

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
