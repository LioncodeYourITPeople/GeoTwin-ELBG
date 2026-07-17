"""Shared SHAP attribution DTOs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class FeatureAttribution:
    name: str
    value: float | None
    shap: float


@dataclass
class AttributionBundle:
    """Local SHAP explanation for one prediction."""

    model: str
    pilot_case: str
    target: str
    method: str
    base_value: float | None = None
    features: list[FeatureAttribution] = field(default_factory=list)
    top_k: list[FeatureAttribution] = field(default_factory=list)

    def to_dict(self, *, top_k: int = 10) -> dict[str, Any]:
        ranked = sorted(self.features, key=lambda item: abs(item.shap), reverse=True)
        top = self.top_k or ranked[:top_k]
        return {
            "model": self.model,
            "pilot_case": self.pilot_case,
            "target": self.target,
            "method": self.method,
            "base_value": self.base_value,
            "features": [
                {"name": item.name, "value": item.value, "shap": item.shap}
                for item in self.features
            ],
            "top_k": [
                {"name": item.name, "value": item.value, "shap": item.shap}
                for item in top[:top_k]
            ],
        }


def bundles_to_transparency(
    bundles: list[AttributionBundle] | None,
    *,
    top_k: int = 10,
) -> tuple[bool, list[dict[str, Any]], str]:
    """Return (shap_available, attribution dicts, method label)."""
    if not bundles:
        return False, [], "SHAP feature attribution (planned)"
    payloads = [bundle.to_dict(top_k=top_k) for bundle in bundles]
    methods = sorted({bundle.method for bundle in bundles})
    method = methods[0] if len(methods) == 1 else "SHAP feature attribution"
    return True, payloads, method
