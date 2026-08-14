"""Tests for what-if geometry helpers and spatial perturbations."""

from __future__ import annotations

import pandas as pd
import pytest

from ml.whatif.errors import InvalidInterventionError
from ml.whatif.geometry import point_in_geometry, validate_geojson_geometry
from ml.whatif.interventions import Intervention, list_intervention_types, validate_intervention
from ml.whatif.perturb import apply_intervention, perturbation_summary

# Inside Nestos municipal AOI (sources/pilot_regions.py).
NESTOS_SQUARE = {
    "type": "Polygon",
    "coordinates": [
        [
            [24.60, 41.10],
            [24.75, 41.10],
            [24.75, 41.20],
            [24.60, 41.20],
            [24.60, 41.10],
        ],
    ],
}


def test_point_in_polygon() -> None:
    assert point_in_geometry(24.68, 41.15, NESTOS_SQUARE)
    assert not point_in_geometry(25.0, 41.15, NESTOS_SQUARE)


def test_validate_geojson_rejects_point() -> None:
    with pytest.raises(InvalidInterventionError):
        validate_geojson_geometry({"type": "Point", "coordinates": [0, 0]})


def test_intervention_requires_geometry_flag() -> None:
    types = {item["type"]: item for item in list_intervention_types()}
    assert types["traffic_reduction"]["requires_geometry"] is True
    assert types["column_scale"]["requires_geometry"] is False


def test_geometry_accepted_for_traffic_reduction() -> None:
    intervention = validate_intervention(
        {
            "type": "traffic_reduction",
            "params": {"percent": 20},
            "geometry": NESTOS_SQUARE,
            "pilot_cases": ["nestos"],
            "label": "Downtown zone",
        },
    )
    assert intervention.geometry is not None
    assert intervention.label == "Downtown zone"


def test_geometry_outside_pilot_rejected() -> None:
    outside = {
        "type": "Polygon",
        "coordinates": [
            [
                [10.0, 10.0],
                [10.1, 10.0],
                [10.1, 10.1],
                [10.0, 10.1],
                [10.0, 10.0],
            ],
        ],
    }
    with pytest.raises(InvalidInterventionError, match="pilot AOI"):
        validate_intervention(
            {
                "type": "traffic_reduction",
                "params": {"percent": 20},
                "geometry": outside,
            },
        )


def test_geometry_constrained_perturbation() -> None:
    frame = pd.DataFrame(
        [
            {
                "pilot_case": "nestos",
                "longitude": 24.68,
                "latitude": 41.15,
                "osm_road_count": 100.0,
            },
            {
                "pilot_case": "nestos",
                "longitude": 24.90,
                "latitude": 41.15,
                "osm_road_count": 100.0,
            },
        ],
    )
    intervention = Intervention(
        type="traffic_reduction",
        params={"percent": 50},
        geometry=NESTOS_SQUARE,
    )
    scenario, _warnings = apply_intervention(frame, intervention)
    assert scenario.loc[0, "osm_road_count"] == pytest.approx(50.0)
    assert scenario.loc[1, "osm_road_count"] == pytest.approx(100.0)

    summary = perturbation_summary(frame, scenario, (intervention,))
    assert summary["spatial_coverage"][0]["coverage"] == "geometry_constrained"
