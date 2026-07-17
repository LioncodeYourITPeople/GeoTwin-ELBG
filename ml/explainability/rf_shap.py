"""SHAP TreeExplainer attributions for Random Forest risk models."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from ml.explainability.types import AttributionBundle, FeatureAttribution
from ml.forest.risk import RISK_LEVEL_NAMES, RiskLevel

logger = logging.getLogger(__name__)

MODEL_NAME = "random-forest-risk"
METHOD = "SHAP TreeExplainer"


def _high_class_index(model: RandomForestClassifier) -> int:
    classes = list(getattr(model, "classes_", []))
    if RiskLevel.HIGH in classes:
        return classes.index(RiskLevel.HIGH)
    if "high" in classes:
        return classes.index("high")
    if len(classes) >= 3:
        return len(classes) - 1
    return 0


def explain_random_forest_rows(
    model: RandomForestClassifier,
    frame: pd.DataFrame,
    feature_columns: tuple[str, ...] | list[str],
    *,
    pilot_column: str = "pilot_case",
    target: str = "risk_class_high",
) -> dict[str, AttributionBundle]:
    """Compute per-row SHAP attributions keyed by pilot_case."""
    if frame.empty or not feature_columns:
        return {}

    try:
        import shap
    except ImportError:
        logger.warning("shap package not installed; skipping RF attributions")
        return {}

    columns = list(feature_columns)
    missing = [col for col in columns if col not in frame.columns]
    if missing:
        logger.warning("RF SHAP skipped; missing features: %s", ", ".join(missing[:8]))
        return {}

    features = (
        frame[columns]
        .apply(pd.to_numeric, errors="coerce")
        .fillna(0.0)
        .astype(np.float64)
    )
    if features.empty:
        return {}

    try:
        explainer = shap.TreeExplainer(model)
        raw_values = explainer.shap_values(features)
        expected = explainer.expected_value
    except Exception:
        logger.exception("RF TreeExplainer failed")
        return {}

    class_idx = _high_class_index(model)
    if isinstance(raw_values, list):
        shap_matrix = np.asarray(raw_values[class_idx], dtype=np.float64)
        if isinstance(expected, (list, tuple, np.ndarray)):
            base_value = float(np.asarray(expected).reshape(-1)[class_idx])
        else:
            base_value = float(expected)
    else:
        shap_matrix = np.asarray(raw_values, dtype=np.float64)
        if shap_matrix.ndim == 3:
            # (n_samples, n_classes, n_features) or (n_samples, n_features, n_classes)
            if shap_matrix.shape[1] == len(getattr(model, "classes_", [])):
                shap_matrix = shap_matrix[:, class_idx, :]
            elif shap_matrix.shape[-1] == len(getattr(model, "classes_", [])):
                shap_matrix = shap_matrix[:, :, class_idx]
            else:
                shap_matrix = shap_matrix[:, 0, :]
        base_value = (
            float(np.asarray(expected).reshape(-1)[class_idx])
            if isinstance(expected, (list, tuple, np.ndarray))
            else float(expected)
        )

    bundles: dict[str, AttributionBundle] = {}
    for row_idx, (_, row) in enumerate(frame.iterrows()):
        pilot = str(row.get(pilot_column, f"row-{row_idx}"))
        feature_attrs: list[FeatureAttribution] = []
        for col_idx, name in enumerate(columns):
            raw_val = features.iloc[row_idx, col_idx]
            feature_attrs.append(
                FeatureAttribution(
                    name=name,
                    value=float(raw_val) if np.isfinite(raw_val) else None,
                    shap=float(shap_matrix[row_idx, col_idx]),
                ),
            )
        bundles[pilot] = AttributionBundle(
            model=MODEL_NAME,
            pilot_case=pilot,
            target=target,
            method=METHOD,
            base_value=base_value,
            features=feature_attrs,
        )
    return bundles


def global_mean_abs_shap(
    bundles: dict[str, AttributionBundle],
) -> dict[str, float]:
    """Aggregate mean |SHAP| across pilots for metrics persistence."""
    totals: dict[str, float] = {}
    counts: dict[str, int] = {}
    for bundle in bundles.values():
        for item in bundle.features:
            totals[item.name] = totals.get(item.name, 0.0) + abs(item.shap)
            counts[item.name] = counts.get(item.name, 0) + 1
    return {
        name: totals[name] / counts[name]
        for name in totals
        if counts[name] > 0
    }


def attribution_summary_payload(
    bundles: dict[str, AttributionBundle],
) -> dict[str, Any]:
    return {
        "method": METHOD,
        "model": MODEL_NAME,
        "class_focus": RISK_LEVEL_NAMES[RiskLevel.HIGH],
        "mean_abs_shap": global_mean_abs_shap(bundles),
        "pilots": {pilot: bundle.to_dict() for pilot, bundle in bundles.items()},
    }
