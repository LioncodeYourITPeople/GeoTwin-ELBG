"""Load dataset artifacts for LSTM training and inference."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.preprocessing import StandardScaler

from ml.prediction.config import DatasetPaths


def json_default(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, tuple):
        return list(value)
    raise TypeError(f"Object of type {type(value)!r} is not JSON serializable")


@dataclass(frozen=True, slots=True)
class DatasetManifest:
    feature_columns: tuple[str, ...]
    target_columns: tuple[str, ...]
    pilot_cases: tuple[str, ...]
    freq: str
    raw: dict[str, Any]

    @classmethod
    def load(cls, path: Path) -> DatasetManifest:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        config = data.get("config", {})
        return cls(
            feature_columns=tuple(data.get("feature_columns", ())),
            target_columns=tuple(data.get("target_columns", ())),
            pilot_cases=tuple(config.get("pilot_cases", ())),
            freq=str(config.get("freq", "6h")),
            raw=data,
        )


def load_manifest(paths: DatasetPaths) -> DatasetManifest:
    if not paths.manifest_path.exists():
        raise FileNotFoundError(f"Dataset manifest not found: {paths.manifest_path}")
    return DatasetManifest.load(paths.manifest_path)


def load_scaler(paths: DatasetPaths) -> StandardScaler:
    if not paths.scaler_path.exists():
        raise FileNotFoundError(f"Scaler not found: {paths.scaler_path}")
    return joblib.load(paths.scaler_path)


def load_split_frame(paths: DatasetPaths, split: str) -> pd.DataFrame:
    split_paths = {
        "train": paths.train_path,
        "val": paths.val_path,
        "test": paths.test_path,
    }
    if split not in split_paths:
        raise ValueError(f"Unknown split: {split}")
    path = split_paths[split]
    if not path.exists():
        raise FileNotFoundError(f"Split parquet not found: {path}")
    frame = pd.read_parquet(path)
    if "observed_at" in frame.columns:
        frame = frame.sort_values(["pilot_case", "observed_at"]).reset_index(drop=True)
    return frame


def resolve_dataset_paths(dataset_dir: Path) -> DatasetPaths:
    paths = DatasetPaths.from_dir(dataset_dir)
    missing = [
        p.name
        for p in (
            paths.train_path,
            paths.val_path,
            paths.test_path,
            paths.manifest_path,
            paths.scaler_path,
        )
        if not p.exists()
    ]
    if missing:
        raise FileNotFoundError(
            f"Missing dataset artifacts in {dataset_dir}: {', '.join(missing)}",
        )
    return paths
