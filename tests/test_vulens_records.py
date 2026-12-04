"""VuLens neighbourhood records and response decoding."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from ml.downscaling.grid import build_neighbourhood_grid
from ml.vulens.client import decode_infer_response
from ml.vulens.records import (
    SOURCE_COVARIATES,
    FacilityPoint,
    VulensInputError,
    build_vulens_records,
)
from ml.vulens.run import _cluster_summaries, _restore_cell_identity


def test_records_use_only_supplied_covariates() -> None:
    grid = build_neighbourhood_grid(("nestos",))
    covariates = grid[["cell_id"]].copy()
    covariates["topo_elevation"] = [float(index) for index in range(len(grid))]
    covariates["sat_ndvi_mean"] = 0.4

    built = build_vulens_records(
        ("nestos",),
        covariates=covariates,
        eurostat=pd.DataFrame(),
        facilities=[],
    )

    assert built.entries
    assert set(built.indicator_labels) == {"i01", "i03"}
    assert SOURCE_COVARIATES not in built.missing_sources
    sample = built.entries[0]
    assert "i01" in sample and "isv" in sample
    assert sample["geometry"]["type"] == "Polygon"
    assert "i02" not in sample


def test_records_include_facility_distance_flag() -> None:
    grid = build_neighbourhood_grid(("sandanski",))
    near = grid.iloc[0]
    built = build_vulens_records(
        ("sandanski",),
        covariates=None,
        eurostat=None,
        facilities=[
            FacilityPoint(
                longitude=float(near["longitude"]),
                latitude=float(near["latitude"]),
                kind="school",
            ),
        ],
    )
    assert built.indicator_labels == {"i24a": "far from a school"}
    assert all(entry["i24a"] in (0.0, 1.0) for entry in built.entries)


def test_records_fail_when_nothing_is_available() -> None:
    with pytest.raises(VulensInputError, match="downscaling covariates"):
        build_vulens_records(("nestos",), covariates=None, eurostat=None, facilities=[])


def test_decode_infer_response_accepts_json_string() -> None:
    collection = {"type": "FeatureCollection", "features": []}
    payload = {"outputs": [{"data": [json.dumps(collection)]}]}
    assert decode_infer_response(payload)["type"] == "FeatureCollection"


def test_cluster_summary_uses_plain_names() -> None:
    collection = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
                },
                "properties": {
                    "cluster_label": 1,
                    "kpis": {
                        "concentrated_vulnerabilities": ["i01"],
                        "relative_strengths": ["i03"],
                    },
                },
            },
        ],
    }
    entries = [
        {
            "cell_id": "nestos-000-000",
            "pilot_case": "nestos",
            "geometry": collection["features"][0]["geometry"],
        },
    ]
    _restore_cell_identity(collection, entries)
    assert collection["features"][0]["properties"]["cell_id"] == "nestos-000-000"
    summaries = _cluster_summaries(collection, {"i01": "elevation", "i03": "vegetation"})
    assert summaries[0]["higher"] == ["elevation"]
    assert summaries[0]["lower"] == ["vegetation"]
