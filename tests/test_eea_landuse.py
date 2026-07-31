"""Unit tests for Corine / OSM landuse reference helpers."""

from __future__ import annotations

import json
from pathlib import Path

from sources.eea_landuse import (
    class_for_osm_tags,
    fetch_landuse_features,
    get_corine_landuse_settings,
)
from sources.osm.models import OsmElement


def test_class_for_osm_tags() -> None:
    assert class_for_osm_tags({"landuse": "residential"}) == "urban"
    assert class_for_osm_tags({"landuse": "farmland"}) == "agriculture"
    assert class_for_osm_tags({"natural": "wood"}) == "forest"
    assert class_for_osm_tags({"landuse": "unknown_tag"}) is None


def test_fetch_landuse_from_corine_file(tmp_path: Path, monkeypatch) -> None:
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[24.55, 41.05], [24.85, 41.05], [24.85, 41.25], [24.55, 41.05]]],
                },
                "properties": {"class": "forest", "source_id": "n1"},
            },
        ],
    }
    path = tmp_path / "corine.geojson"
    path.write_text(json.dumps(geojson), encoding="utf-8")

    monkeypatch.setenv("CORINE_LANDUSE_PATH", str(path))
    get_corine_landuse_settings.cache_clear()

    # Avoid live Overpass: both pilots share CORINE_LANDUSE_PATH.
    features = fetch_landuse_features()
    get_corine_landuse_settings.cache_clear()

    assert len(features) >= 2  # one feature per pilot from shared file
    assert all(f.landuse_class == "forest" for f in features)
    assert features[0].properties.get("source") == "eea-corine"


def test_osm_element_mapping_via_feature_helper() -> None:
    from sources.eea_landuse import _feature_from_osm_element

    element = OsmElement(
        element_type="way",
        element_id=42,
        tags={"landuse": "industrial"},
        latitude=None,
        longitude=None,
        nodes=[],
        members=[],
        geometry=[(24.6, 41.1), (24.7, 41.1), (24.7, 41.2), (24.6, 41.1)],
    )
    feat = _feature_from_osm_element("nestos", element)
    assert feat is not None
    assert feat.landuse_class == "urban"
    assert feat.properties["source"] == "osm-landuse-proxy"
