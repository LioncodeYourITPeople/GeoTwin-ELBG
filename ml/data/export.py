"""Export training dataset artifacts to disk."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.preprocessing import StandardScaler

from ml.data.clean import CleanReport
from ml.data.config import DatasetBuildConfig
from ml.data.split import SplitFrames
from ml.sensitivity.covariates import assess_frame_covariates, covariate_status_dict


def _json_default(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"Object of type {type(value)!r} is not JSON serializable")


def export_dataset(
    splits: SplitFrames,
    config: DatasetBuildConfig,
    *,
    warnings: list[str],
    clean_report: CleanReport,
    source_row_counts: dict[str, int],
) -> Path:
    output_dir = config.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    splits.train.to_parquet(output_dir / "train.parquet", index=False)
    splits.val.to_parquet(output_dir / "val.parquet", index=False)
    splits.test.to_parquet(output_dir / "test.parquet", index=False)
    joblib.dump(splits.scaler, output_dir / "scaler.joblib")

    covariate_statuses = assess_frame_covariates(splits.train)
    manifest = {
        "config": {
            "start": config.start,
            "end": config.end,
            "freq": config.freq,
            "pilot_cases": list(config.pilot_cases),
            "target_columns": list(config.target_columns),
            "train_ratio": config.train_ratio,
            "val_ratio": config.val_ratio,
            "test_ratio": config.test_ratio,
            "output_dir": str(config.output_dir),
            "quality_gates": {
                "min_train_rows": config.quality_gates.min_train_rows,
                "min_val_rows": config.quality_gates.min_val_rows,
                "min_weather_coverage": config.quality_gates.min_weather_coverage,
                "require_weather_columns": config.quality_gates.require_weather_columns,
                "require_sensitivity_covariates": (
                    config.quality_gates.require_sensitivity_covariates
                ),
            },
        },
        "row_counts": {
            "train": len(splits.train),
            "val": len(splits.val),
            "test": len(splits.test),
        },
        "feature_columns": list(splits.feature_columns),
        "target_columns": list(config.target_columns),
        "source_row_counts": source_row_counts,
        "covariate_status": covariate_status_dict(covariate_statuses),
        "clean_report": asdict(clean_report),
        "warnings": warnings,
    }

    manifest_path = output_dir / "dataset_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, default=_json_default),
        encoding="utf-8",
    )
    return manifest_path


def load_scaler(path: Path) -> StandardScaler:
    return joblib.load(path)
