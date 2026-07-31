"""Tests for OSM admin-boundary geometry assembly."""

from __future__ import annotations

from sources.inspire_boundaries import features_from_overpass_result
from sources.osm.models import OsmElement, OsmQueryResult


def test_relation_members_become_polygon() -> None:
    # Two outer ways that form a square when merged.
    members = [
        {
            "type": "way",
            "ref": 1,
            "role": "outer",
            "geometry": [
                {"lat": 41.5, "lon": 23.1},
                {"lat": 41.5, "lon": 23.2},
                {"lat": 41.6, "lon": 23.2},
            ],
        },
        {
            "type": "way",
            "ref": 2,
            "role": "outer",
            "geometry": [
                {"lat": 41.6, "lon": 23.2},
                {"lat": 41.6, "lon": 23.1},
                {"lat": 41.5, "lon": 23.1},
            ],
        },
    ]
    result = OsmQueryResult(
        elements=[
            OsmElement(
                element_type="relation",
                element_id=1978212,
                tags={"admin_level": "5", "name": "Сандански", "boundary": "administrative"},
                members=members,
            ),
        ],
    )
    features = features_from_overpass_result("sandanski", result)
    assert len(features) == 1
    assert features[0].admin_level == "5"
    assert features[0].geometry["type"] in {"Polygon", "MultiPolygon"}
