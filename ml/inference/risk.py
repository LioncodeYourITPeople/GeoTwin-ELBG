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
from ml.inference.features import latest_rows_per_pilot, scale_features

logger = logging.getLogger(__name__)


def _optional_float(value: object) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _pollutant_by_pilot(frame: pd.DataFrame, column: str) -> dict[str, float | None]:
    if column not in frame.columns or "pilot_case" not in frame.columns:
        return {}
    values: dict[str, float | None] = {}
    for row in frame.itertuples(index=False):
        pilot = str(getattr(row, "pilot_case", ""))
        values[pilot] = _optional_float(getattr(row, column, None))
    return values


@dataclass(frozen=True, slots=True)
class RiskScorePoint:
    pilot_case: str
    predicted_risk_level: str
    vulnerability_score: float
    pm25: float | None
    no2: float | None
    pm10: float | None
    o3: float | None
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

    # Scale with the training StandardScaler (same as LSTM inference). Score on
    # the scaled copy; keep unscaled pollutant values for published display.
    scaled_latest = scale_features(latest, dataset.feature_columns, dataset.scaler)
    unscaled_pm25 = _pollutant_by_pilot(latest, "pm25")
    unscaled_no2 = _pollutant_by_pilot(latest, "no2")
    unscaled_pm10 = _pollutant_by_pilot(latest, "pm10")
    unscaled_o3 = _pollutant_by_pilot(latest, "o3")

    scored = score_risk_zones(
        model,
        scaled_latest,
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

            point = RiskScorePoint(
                pilot_case=pilot_case,
                predicted_risk_level=str(row.predicted_risk_level),
                vulnerability_score=float(row.vulnerability_score),
                pm25=unscaled_pm25.get(pilot_case),
                no2=unscaled_no2.get(pilot_case),
                pm10=unscaled_pm10.get(pilot_case),
                o3=unscaled_o3.get(pilot_case),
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
