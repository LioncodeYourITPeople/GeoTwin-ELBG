"""Score health risk levels and export red-zone GeoJSON."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from ml.data.dataset import load_training_dataset
from ml.data.schema import PRIMARY_POLLUTANT_COLUMNS
from ml.forest.risk import (
    RISK_LEVEL_NAMES,
    RiskLabelConfig,
    RiskLevel,
    classifier_feature_columns,
    derive_risk_labels,
    risk_level_name,
)


@dataclass(frozen=True, slots=True)
class ScoreConfig:
    model_dir: Path
    dataset_dir: Path
    output_dir: Path | None = None
    split: str = "test"
    risk_config: RiskLabelConfig | None = None


@dataclass
class ScoreResult:
    output_dir: Path
    scores_path: Path
    red_zones_path: Path
    total_rows: int
    high_risk_rows: int
    high_risk_by_pilot: dict[str, int]


def _split_frame(dataset, split: str) -> pd.DataFrame:
    frames = {
        "train": dataset.train,
        "val": dataset.val,
        "test": dataset.test,
    }
    if split not in frames:
        raise ValueError(f"Unknown split: {split}")
    return frames[split]


def vulnerability_score_from_proba(proba_row: list[float]) -> float:
    """Map class probabilities to a 0-1 vulnerability score."""
    if len(proba_row) == 3:
        low, moderate, high = proba_row
        return float(low * 0.0 + moderate * 0.5 + high * 1.0)
    if len(proba_row) == 2:
        return float(proba_row[-1])
    return float(proba_row[0]) if proba_row else 0.0


def score_risk_zones(
    model: RandomForestClassifier,
    frame: pd.DataFrame,
    feature_columns: tuple[str, ...],
    *,
    risk_config: RiskLabelConfig | None = None,
) -> pd.DataFrame:
    """Predict risk class, probability, and vulnerability score for each row."""
    if frame.empty:
        return frame.copy()

    scored = frame.copy()
    features = scored[list(feature_columns)].apply(pd.to_numeric, errors="coerce").astype(
        np.float64,
    )
    predictions = model.predict(features)
    probabilities = model.predict_proba(features)

    scored["predicted_risk_level"] = [risk_level_name(int(value)) for value in predictions]
    scored["vulnerability_score"] = [
        vulnerability_score_from_proba(row.tolist())
        for row in probabilities
    ]

    if risk_config is not None:
        true_labels = derive_risk_labels(scored, config=risk_config)
        scored["true_risk_level"] = [
            risk_level_name(int(value)) if pd.notna(value) else None
            for value in true_labels
        ]

    return scored


def export_red_zones_geojson(
    scored_frame: pd.DataFrame,
    output_path: Path,
) -> Path:
    """Write high-risk observations as a GeoJSON FeatureCollection."""
    output_path = Path(output_path)
    high_risk = scored_frame[
        scored_frame["predicted_risk_level"] == risk_level_name(RiskLevel.HIGH)
    ].copy()
    high_risk = high_risk.dropna(subset=["longitude", "latitude"])

    features: list[dict[str, Any]] = []
    for row in high_risk.itertuples(index=False):
        properties = {
            "risk_level": row.predicted_risk_level,
            "vulnerability_score": float(row.vulnerability_score),
            "pilot_case": getattr(row, "pilot_case", None),
            "municipality": getattr(row, "municipality", None),
            "observed_at": (
                row.observed_at.isoformat()
                if hasattr(row.observed_at, "isoformat")
                else row.observed_at
            ),
        }
        for pollutant in PRIMARY_POLLUTANT_COLUMNS:
            if hasattr(row, pollutant):
                value = getattr(row, pollutant)
                if pd.notna(value):
                    properties[pollutant] = float(value)

        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(row.longitude), float(row.latitude)],
                },
                "properties": properties,
            },
        )

    payload = {"type": "FeatureCollection", "features": features}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output_path


def export_risk_scores_parquet(
    scored_frame: pd.DataFrame,
    output_path: Path,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    scored_frame.to_parquet(output_path, index=False)
    return output_path


def score_random_forest(config: ScoreConfig) -> ScoreResult:
    """Load a trained classifier, score a split, and export red-zone artifacts."""
    model_path = Path(config.model_dir) / "model.joblib"
    if not model_path.is_file():
        raise FileNotFoundError(f"Missing model artifact: {model_path}")

    dataset = load_training_dataset(Path(config.dataset_dir))
    model: RandomForestClassifier = joblib.load(model_path)
    feature_columns = classifier_feature_columns(dataset.feature_columns)
    frame = _split_frame(dataset, config.split)

    scored = score_risk_zones(
        model,
        frame,
        feature_columns,
        risk_config=config.risk_config,
    )

    output_dir = Path(config.output_dir or config.model_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    scores_path = export_risk_scores_parquet(scored, output_dir / "risk_scores.parquet")
    red_zones_path = export_red_zones_geojson(scored, output_dir / "red_zones.geojson")

    high_risk = scored[scored["predicted_risk_level"] == risk_level_name(RiskLevel.HIGH)]
    by_pilot: dict[str, int] = {}
    if not high_risk.empty and "pilot_case" in high_risk.columns:
        by_pilot = {
            str(pilot): int(count)
            for pilot, count in high_risk["pilot_case"].value_counts().items()
        }

    return ScoreResult(
        output_dir=output_dir,
        scores_path=scores_path,
        red_zones_path=red_zones_path,
        total_rows=len(scored),
        high_risk_rows=len(high_risk),
        high_risk_by_pilot=by_pilot,
    )
