"""Scenario intervention definitions and registry."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ml.whatif.errors import InvalidInterventionError

INTERVENTION_TYPES: dict[str, dict[str, Any]] = {
    "traffic_reduction": {
        "label": "Traffic reduction",
        "description": "Reduce mobility proxy via OSM road-network counts.",
        "params": {
            "percent": {
                "type": "float",
                "min": 0.0,
                "max": 100.0,
                "required": True,
                "description": "Percentage reduction in road counts (0–100).",
            },
        },
        "target_columns": ("osm_road_count", "osm_hwy_*"),
    },
    "road_closure": {
        "label": "Road closure",
        "description": "Close specific highway types by zeroing OSM counts.",
        "params": {
            "highway_types": {
                "type": "list[str]",
                "required": True,
                "description": "Highway types to close (e.g. motorway, primary).",
            },
        },
        "target_columns": ("osm_hwy_{type}",),
    },
    "greening": {
        "label": "Greening / tree planting",
        "description": "Increase vegetation index (NDVI) satellite covariate.",
        "params": {
            "ndvi_delta": {
                "type": "float",
                "required": False,
                "description": "Absolute NDVI increase (clamped to [-1, 1]).",
            },
            "percent": {
                "type": "float",
                "min": 0.0,
                "required": False,
                "description": "Relative NDVI increase as a percentage.",
            },
        },
        "target_columns": ("sat_ndvi_mean", "sat_ndvi_std"),
    },
    "industrial_reduction": {
        "label": "Industrial activity reduction",
        "description": "Reduce satellite NO2 and aerosol covariates.",
        "params": {
            "percent": {
                "type": "float",
                "min": 0.0,
                "max": 100.0,
                "required": True,
                "description": "Percentage reduction in industrial proxies (0–100).",
            },
        },
        "target_columns": ("sat_no2_mean", "sat_aerosol_mean"),
    },
    "column_scale": {
        "label": "Column scale",
        "description": "Generic multiplier on a single feature column.",
        "params": {
            "column": {
                "type": "str",
                "required": True,
                "description": "Feature column name to scale.",
            },
            "factor": {
                "type": "float",
                "required": True,
                "description": "Multiplicative factor to apply.",
            },
        },
        "target_columns": ("{column}",),
    },
}


@dataclass(frozen=True, slots=True)
class Intervention:
    """A single policy lever applied to model input covariates."""

    type: str
    pilot_cases: tuple[str, ...] | None = None
    params: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.type not in INTERVENTION_TYPES:
            raise InvalidInterventionError(f"Unknown intervention type: {self.type}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "pilot_cases": list(self.pilot_cases) if self.pilot_cases else None,
            "params": dict(self.params),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Intervention:
        pilot_cases = data.get("pilot_cases")
        return cls(
            type=str(data["type"]),
            pilot_cases=tuple(pilot_cases) if pilot_cases else None,
            params=dict(data.get("params") or {}),
        )


@dataclass(frozen=True, slots=True)
class ScenarioDefinition:
    """Named collection of interventions representing a what-if scenario."""

    name: str
    description: str = ""
    interventions: tuple[Intervention, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "interventions": [item.to_dict() for item in self.interventions],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ScenarioDefinition:
        interventions = tuple(
            Intervention.from_dict(item) for item in data.get("interventions", [])
        )
        return cls(
            name=str(data["name"]),
            description=str(data.get("description", "")),
            interventions=interventions,
        )


def list_intervention_types() -> list[dict[str, Any]]:
    """Return intervention metadata for API consumers."""
    return [
        {
            "type": key,
            "label": meta["label"],
            "description": meta["description"],
            "params": meta["params"],
            "target_columns": meta["target_columns"],
        }
        for key, meta in INTERVENTION_TYPES.items()
    ]
