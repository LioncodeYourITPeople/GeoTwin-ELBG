"""Random Forest risk scoring for production inference."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from ml.data.dataset import load_training_dataset
from ml.explainability.rf_shap import explain_random_forest_rows
from ml.explainability.types import AttributionBundle
from ml.forest.risk import RiskLabelConfig, classifier_feature_columns
from ml.forest.score import score_risk_zones
from ml.inference.errors import ModelNotFoundError
from ml.inference.features import latest_rows_per_pilot

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RiskScorePoint:
    pilot_case: str
    predicted_risk_level: str
    vulnerability_score: float
    pm25: float | None
    no2: float | None
    observed_at: datetime
    longitude: float
    latitude: float
    municipality: str
    country_code: str


@dataclass
class RiskScoreResult:
    model_dir: Path
    scores: list[RiskScorePoint] = field(default_factory=list)
    high_risk_pilots: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    pilot_errors: dict[str, str] = field(default_factory=dict)
    attributions: dict[str, AttributionBundle] = field(default_factory=dict)


def _load_rf_metrics(model_dir: Path) -> dict:
    metrics_path = model_dir / "metrics.json"
    if metrics_path.exists():
        return json.loads(metrics_path.read_text(encoding="utf-8"))
    return {}


def run_risk_scoring(
    featured_frame: pd.DataFrame,
    *,
    model_dir: Path,
    dataset_dir: Path,
    risk_config: RiskLabelConfig | None = None,
) -> RiskScoreResult:
    """Score the latest observation per pilot case with the production RF model."""
    model_dir = Path(model_dir)
    model_path = model_dir / "model.joblib"
    if not model_path.is_file():
        raise ModelNotFoundError(f"Missing RF model artifact: {model_path}")

    dataset = load_training_dataset(Path(dataset_dir))
    model: RandomForestClassifier = joblib.load(model_path)
    feature_columns = classifier_feature_columns(dataset.feature_columns)

    latest = latest_rows_per_pilot(featured_frame)
    if latest.empty:
        return RiskScoreResult(
            model_dir=model_dir,
            warnings=["No rows available for risk scoring"],
        )

    scored = score_risk_zones(
        model,
        latest,
        feature_columns,
        risk_config=risk_config,
    )

    result = RiskScoreResult(model_dir=model_dir)
    try:
        result.attributions = explain_random_forest_rows(
            model,
            scored,
            feature_columns,
        )
    except Exception as exc:
        logger.warning("RF SHAP attributions unavailable: %s", exc)
        result.warnings.append(f"shap: {exc}")

    for row in scored.itertuples(index=False):
        pilot_case = str(getattr(row, "pilot_case", ""))
        try:
            observed_at = getattr(row, "observed_at")
            if hasattr(observed_at, "to_pydatetime"):
                observed_at = observed_at.to_pydatetime()

            pm25_val = getattr(row, "pm25", None)
            no2_val = getattr(row, "no2", None)
            point = RiskScorePoint(
                pilot_case=pilot_case,
                predicted_risk_level=str(row.predicted_risk_level),
                vulnerability_score=float(row.vulnerability_score),
                pm25=float(pm25_val) if pm25_val is not None and pd.notna(pm25_val) else None,
                no2=float(no2_val) if no2_val is not None and pd.notna(no2_val) else None,
                observed_at=observed_at,
                longitude=float(getattr(row, "longitude", 0.0)),
                latitude=float(getattr(row, "latitude", 0.0)),
                municipality=str(getattr(row, "municipality", pilot_case)),
                country_code=str(getattr(row, "country_code", "GR")),
            )
            result.scores.append(point)
            if point.predicted_risk_level == "high":
                result.high_risk_pilots.append(pilot_case)
        except (TypeError, ValueError) as exc:
            result.pilot_errors[pilot_case] = str(exc)

    logger.info(
        "RF risk scoring complete: %s pilots, %s high risk",
        len(result.scores),
        len(result.high_risk_pilots),
    )
    return result
