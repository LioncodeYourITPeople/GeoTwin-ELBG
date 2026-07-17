"""Tests for build_transparency() EU AI Act metadata."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ml.governance.proposals import build_transparency


def test_build_transparency_defaults_honest_shap():
    payload = build_transparency()
    assert payload["risk_classification"] == "limited_risk"
    assert payload["explainability"]["shap_available"] is False
    assert "processing_purpose" in payload
    assert payload["human_oversight_url"] == "/help/ai-transparency"
    assert payload["disclaimer"]
    assert payload["disclaimer_el"]


def test_build_transparency_explicit_shap_when_available():
    payload = build_transparency(shap_available=True)
    assert payload["explainability"]["shap_available"] is True
    assert "SHAP" in payload["explainability"]["method"]


def test_build_transparency_includes_attributions():
    payload = build_transparency(
        shap_attributions=[
            {
                "model": "random-forest-risk",
                "pilot_case": "nestos",
                "target": "risk_class_high",
                "method": "SHAP TreeExplainer",
                "top_k": [{"name": "pm25", "value": 40.0, "shap": 0.2}],
            },
        ],
    )
    assert payload["explainability"]["shap_available"] is True
    assert payload["explainability"]["attributions"][0]["model"] == "random-forest-risk"
    assert "TreeExplainer" in payload["explainability"]["method"]
