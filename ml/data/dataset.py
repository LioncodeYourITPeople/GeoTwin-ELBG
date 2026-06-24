"""Load exported training dataset artifacts."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import joblib
import pandas as pd
from sklearn.preprocessing import StandardScaler


@dataclass(frozen=True, slots=True)
class TrainingDataset:
    """Parquet splits and metadata from a dataset build."""

    train: pd.DataFrame
    val: pd.DataFrame
    test: pd.DataFrame
    feature_columns: tuple[str, ...]
    target_columns: tuple[str, ...]
    scaler: StandardScaler
    manifest: dict


def load_training_dataset(dataset_dir: Path) -> TrainingDataset:
    """Load train/val/test parquet splits and manifest from a build output directory."""
    dataset_dir = Path(dataset_dir)
    manifest_path = dataset_dir / "dataset_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing dataset manifest: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    feature_columns = tuple(manifest.get("feature_columns", ()))
    target_columns = tuple(manifest.get("target_columns", ()))

    scaler_path = dataset_dir / "scaler.joblib"
    if not scaler_path.is_file():
        raise FileNotFoundError(f"Missing scaler artifact: {scaler_path}")

    return TrainingDataset(
        train=pd.read_parquet(dataset_dir / "train.parquet"),
        val=pd.read_parquet(dataset_dir / "val.parquet"),
        test=pd.read_parquet(dataset_dir / "test.parquet"),
        feature_columns=feature_columns,
        target_columns=target_columns,
        scaler=joblib.load(scaler_path),
        manifest=manifest,
    )
