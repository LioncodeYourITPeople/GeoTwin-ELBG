"""Tests for what-if perturbation logic."""

from __future__ import annotations

import pandas as pd
import pytest

from ml.whatif.errors import InvalidInterventionError
from ml.whatif.interventions import Intervention
from ml.whatif.perturb import apply_intervention, apply_interventions


def _sample_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "pilot_case": ["nestos", "nestos", "sandanski"],
            "osm_road_count": [100.0, 100.0, 80.0],
            "osm_hwy_primary": [40.0, 40.0, 30.0],
            "osm_hwy_motorway": [10.0, 10.0, 5.0],
            "sat_ndvi_mean": [0.4, 0.4, 0.3],
            "sat_ndvi_std": [0.05, 0.05, 0.04],
            "sat_no2_mean": [50.0, 50.0, 40.0],
            "sat_aerosol_mean": [20.0, 20.0, 15.0],
        },
    )


def test_traffic_reduction_scales_osm_columns() -> None:
    frame = _sample_frame()
    intervention = Intervention(type="traffic_reduction", params={"percent": 25.0})
    result, warnings = apply_intervention(frame, intervention)
    assert warnings == []
    assert result.loc[0, "osm_road_count"] == pytest.approx(75.0)
    assert result.loc[0, "osm_hwy_primary"] == pytest.approx(30.0)
    assert result.loc[2, "osm_road_count"] == pytest.approx(60.0)


def test_traffic_reduction_respects_pilot_filter() -> None:
    frame = _sample_frame()
    intervention = Intervention(
        type="traffic_reduction",
        pilot_cases=("nestos",),
        params={"percent": 50.0},
    )
    result, _warnings = apply_intervention(frame, intervention)
    assert result.loc[0, "osm_road_count"] == pytest.approx(50.0)
    assert result.loc[2, "osm_road_count"] == pytest.approx(80.0)


def test_road_closure_zeros_highway_type() -> None:
    frame = _sample_frame()
    intervention = Intervention(
        type="road_closure",
        params={"highway_types": ["motorway"]},
    )
    result, _warnings = apply_intervention(frame, intervention)
    assert result["osm_hwy_motorway"].tolist() == [0.0, 0.0, 0.0]
    assert result.loc[0, "osm_hwy_primary"] == pytest.approx(40.0)


def test_greening_increases_ndvi_with_clamp() -> None:
    frame = _sample_frame()
    intervention = Intervention(type="greening", params={"ndvi_delta": 0.2})
    result, _warnings = apply_intervention(frame, intervention)
    assert result.loc[0, "sat_ndvi_mean"] == pytest.approx(0.6)
    assert result.loc[2, "sat_ndvi_mean"] == pytest.approx(0.5)


def test_greening_percent_increases_ndvi() -> None:
    frame = _sample_frame()
    intervention = Intervention(type="greening", params={"percent": 10.0})
    result, _warnings = apply_intervention(frame, intervention)
    assert result.loc[0, "sat_ndvi_mean"] == pytest.approx(0.44)


def test_greening_clamps_ndvi_to_one() -> None:
    frame = _sample_frame()
    frame.loc[:, "sat_ndvi_mean"] = 0.95
    intervention = Intervention(type="greening", params={"ndvi_delta": 0.2})
    result, _warnings = apply_intervention(frame, intervention)
    assert result["sat_ndvi_mean"].max() == pytest.approx(1.0)


def test_industrial_reduction_scales_satellite_columns() -> None:
    frame = _sample_frame()
    intervention = Intervention(type="industrial_reduction", params={"percent": 20.0})
    result, _warnings = apply_intervention(frame, intervention)
    assert result.loc[0, "sat_no2_mean"] == pytest.approx(40.0)
    assert result.loc[0, "sat_aerosol_mean"] == pytest.approx(16.0)


def test_column_scale_generic() -> None:
    frame = _sample_frame()
    intervention = Intervention(
        type="column_scale",
        params={"column": "sat_no2_mean", "factor": 0.5},
    )
    result, _warnings = apply_intervention(frame, intervention)
    assert result.loc[0, "sat_no2_mean"] == pytest.approx(25.0)


def test_apply_interventions_sequential() -> None:
    frame = _sample_frame()
    interventions = (
        Intervention(type="traffic_reduction", params={"percent": 10.0}),
        Intervention(type="greening", params={"ndvi_delta": 0.1}),
    )
    result, warnings = apply_interventions(frame, interventions)
    assert warnings == []
    assert result.loc[0, "osm_road_count"] == pytest.approx(90.0)
    assert result.loc[0, "sat_ndvi_mean"] == pytest.approx(0.5)


def test_invalid_intervention_percent() -> None:
    frame = _sample_frame()
    intervention = Intervention(type="traffic_reduction", params={"percent": 150.0})
    with pytest.raises(InvalidInterventionError):
        apply_intervention(frame, intervention)


def test_traffic_reduction_fails_without_osm_columns() -> None:
    frame = pd.DataFrame({"pilot_case": ["nestos"], "sat_ndvi_mean": [0.4]})
    intervention = Intervention(type="traffic_reduction", params={"percent": 10.0})
    with pytest.raises(InvalidInterventionError, match="osm_"):
        apply_intervention(frame, intervention)


def test_greening_fails_without_ndvi() -> None:
    frame = pd.DataFrame({"pilot_case": ["nestos"], "osm_road_count": [10.0]})
    intervention = Intervention(type="greening", params={"ndvi_delta": 0.1})
    with pytest.raises(InvalidInterventionError, match="sat_ndvi_mean"):
        apply_intervention(frame, intervention)


def test_industrial_reduction_fails_without_sat_columns() -> None:
    frame = pd.DataFrame({"pilot_case": ["nestos"], "osm_road_count": [10.0]})
    intervention = Intervention(type="industrial_reduction", params={"percent": 10.0})
    with pytest.raises(InvalidInterventionError, match="sat_no2_mean or sat_aerosol_mean"):
        apply_intervention(frame, intervention)


def test_road_closure_fails_when_no_highway_columns_match() -> None:
    frame = pd.DataFrame({"pilot_case": ["nestos"], "osm_road_count": [10.0]})
    intervention = Intervention(
        type="road_closure",
        params={"highway_types": ["motorway"]},
    )
    with pytest.raises(InvalidInterventionError, match="matched no highway"):
        apply_intervention(frame, intervention)


def test_industrial_reduction_partial_skip_warns() -> None:
    frame = pd.DataFrame(
        {
            "pilot_case": ["nestos"],
            "sat_no2_mean": [50.0],
        },
    )
    intervention = Intervention(type="industrial_reduction", params={"percent": 20.0})
    result, warnings = apply_intervention(frame, intervention)
    assert result.loc[0, "sat_no2_mean"] == pytest.approx(40.0)
    assert any("sat_aerosol_mean" in w for w in warnings)
