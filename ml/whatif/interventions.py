"""Scenario intervention definitions and registry."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ml.whatif.errors import InvalidInterventionError
from ml.whatif.geometry import assert_geometry_within_pilots, validate_geojson_geometry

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
        "requires_geometry": True,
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
        "requires_geometry": True,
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
        "requires_geometry": True,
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
        "requires_geometry": True,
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
        "requires_geometry": False,
    },
}


@dataclass(frozen=True, slots=True)
class Intervention:
    """A single policy lever applied to model input covariates."""

    type: str
    pilot_cases: tuple[str, ...] | None = None
    params: dict[str, Any] = field(default_factory=dict)
    geometry: dict[str, Any] | None = None
    label: str | None = None

    def __post_init__(self) -> None:
        if self.type not in INTERVENTION_TYPES:
            raise InvalidInterventionError(f"Unknown intervention type: {self.type}")

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "type": self.type,
            "pilot_cases": list(self.pilot_cases) if self.pilot_cases else None,
            "params": dict(self.params),
        }
        if self.geometry is not None:
            payload["geometry"] = self.geometry
        if self.label:
            payload["label"] = self.label
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Intervention:
        return validate_intervention(data)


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
            "target_columns": list(meta["target_columns"]),
            "requires_geometry": bool(meta.get("requires_geometry")),
        }
        for key, meta in INTERVENTION_TYPES.items()
    ]


def validate_intervention(intervention: Intervention | dict[str, Any]) -> Intervention:
    """Normalize and validate an intervention, including optional geometry."""
    if isinstance(intervention, Intervention):
        raw_type = intervention.type
        raw_params = dict(intervention.params)
        raw_pilots = intervention.pilot_cases
        raw_geometry = intervention.geometry
        raw_label = intervention.label
    else:
        raw_type = str(intervention.get("type") or "")
        raw_params = dict(intervention.get("params") or {})
        pilots = intervention.get("pilot_cases")
        raw_pilots = tuple(pilots) if pilots is not None else None
        raw_geometry = intervention.get("geometry")
        raw_label = str(intervention["label"]) if intervention.get("label") else None

    meta = INTERVENTION_TYPES.get(raw_type)
    if meta is None:
        raise InvalidInterventionError(f"Unknown intervention type: {raw_type}")
    for name, spec in (meta.get("params") or {}).items():
        if spec.get("required") and name not in raw_params:
            raise InvalidInterventionError(f"Missing required param '{name}' for {raw_type}")

    geometry = validate_geojson_geometry(raw_geometry)
    assert_geometry_within_pilots(geometry, raw_pilots)
    return Intervention(
        type=raw_type,
        pilot_cases=raw_pilots,
        params=raw_params,
        geometry=geometry,
        label=raw_label,
    )
