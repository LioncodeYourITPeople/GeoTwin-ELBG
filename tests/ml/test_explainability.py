"""Tests for SHAP explainability helpers."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier

shap = pytest.importorskip("shap")

from ml.explainability.rf_shap import explain_random_forest_rows
from ml.explainability.types import bundles_to_transparency


def test_explain_random_forest_rows_returns_pilot_bundles() -> None:
    frame = pd.DataFrame(
        {
            "pilot_case": ["nestos", "sandanski"],
            "feat_a": [1.0, 3.0],
            "feat_b": [2.0, 1.0],
            "feat_c": [0.5, 0.8],
        },
    )
    model = RandomForestClassifier(n_estimators=8, random_state=0)
    model.fit(frame[["feat_a", "feat_b", "feat_c"]], [0, 2])

    bundles = explain_random_forest_rows(
        model,
        frame,
        ("feat_a", "feat_b", "feat_c"),
    )
    assert set(bundles) == {"nestos", "sandanski"}
    nestos = bundles["nestos"]
    assert nestos.model == "random-forest-risk"
    assert nestos.method == "SHAP TreeExplainer"
    assert len(nestos.features) == 3
    assert sum(abs(item.shap) for item in nestos.features) > 0

    available, payloads, method = bundles_to_transparency([nestos])
    assert available is True
    assert payloads[0]["pilot_case"] == "nestos"
    assert "TreeExplainer" in method


def test_explain_random_forest_empty_frame() -> None:
    model = RandomForestClassifier(n_estimators=4, random_state=0)
    model.fit(np.array([[0.0, 1.0], [1.0, 0.0]]), [0, 1])
    bundles = explain_random_forest_rows(
        model,
        pd.DataFrame(columns=["pilot_case", "feat_a", "feat_b"]),
        ("feat_a", "feat_b"),
    )
    assert bundles == {}
