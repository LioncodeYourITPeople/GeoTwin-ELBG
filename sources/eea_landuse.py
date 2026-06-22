"""EEA CORINE / land-use reference polygons for pilot regions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sources.models import GeoBBox
from sources.pilot_regions import PILOT_REGIONS


@dataclass(frozen=True)
class LanduseFeature:
    source_id: str
    pilot_region: str
    landuse_class: str
    geometry: dict[str, Any]
    properties: dict[str, Any]


def _mock_landuse_for_bbox(region_id: str, bbox: GeoBBox) -> list[LanduseFeature]:
    """Synthetic land-use polygons clipped to each pilot bbox (dev / mock mode)."""
    west, south, east, north = bbox.west, bbox.south, bbox.east, bbox.north
    mid_lon = (west + east) / 2
    mid_lat = (south + north) / 2
    classes = [
        ("forest", west, south, mid_lon, mid_lat),
        ("urban", mid_lon, south, east, mid_lat),
        ("agriculture", west, mid_lat, east, north),
    ]
    features: list[LanduseFeature] = []
    for index, (landuse_class, w, s, e, n) in enumerate(classes):
        features.append(
            LanduseFeature(
                source_id=f"{region_id}-corine-{index}",
                pilot_region=region_id,
                landuse_class=landuse_class,
                geometry={
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [w, s],
                            [e, s],
                            [e, n],
                            [w, n],
                            [w, s],
                        ],
                    ],
                },
                properties={"source": "eea-corine-mock", "class": landuse_class},
            ),
        )
    return features


def fetch_landuse_features(*, use_mock: bool = True) -> list[LanduseFeature]:
    """Return land-use polygons for all pilot regions."""
    if use_mock:
        features: list[LanduseFeature] = []
        for region in PILOT_REGIONS:
            features.extend(_mock_landuse_for_bbox(region.region_id, region.bbox))
        return features
    return _mock_landuse_for_bbox(PILOT_REGIONS[0].region_id, PILOT_REGIONS[0].bbox)
