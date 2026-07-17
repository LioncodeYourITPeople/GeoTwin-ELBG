"""Model explainability helpers (SHAP attributions)."""

from ml.explainability.lstm_shap import explain_lstm_windows
from ml.explainability.rf_shap import explain_random_forest_rows
from ml.explainability.types import AttributionBundle, FeatureAttribution, bundles_to_transparency

__all__ = [
    "AttributionBundle",
    "FeatureAttribution",
    "bundles_to_transparency",
    "explain_lstm_windows",
    "explain_random_forest_rows",
]
