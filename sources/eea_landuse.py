"""EEA CORINE / land-use reference polygons for pilot regions.

Prefer configured Corine GeoJSON (`CORINE_*_PATH`). When unset, fall back to a
live OSM landuse/natural Overpass query (Corine-class proxy — not synthetic).
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from sources.models import GeoBBox
from sources.osm.models import OsmElement
from sources.osm.service import fetch_landuse_in_bbox
from sources.pilot_regions import PILOT_REGIONS, PilotRegion

logger = logging.getLogger(__name__)

# Coarse CLC-like labels used by map styles / ML covariates.
CORINE_CLASS_CODES: dict[str, int] = {
    "forest": 311,
    "urban": 111,
    "agriculture": 211,
    "water": 512,
    "wetland": 411,
}

OSM_LANDUSE_TO_CLASS: dict[str, str] = {
    "residential": "urban",
    "commercial": "urban",
    "industrial": "urban",
    "retail": "urban",
    "construction": "urban",
    "garages": "urban",
    "railway": "urban",
    "farmland": "agriculture",
    "farmyard": "agriculture",
    "orchard": "agriculture",
    "vineyard": "agriculture",
    "allotments": "agriculture",
    "meadow": "agriculture",
    "grass": "agriculture",
    "greenhouse_horticulture": "agriculture",
    "forest": "forest",
    "wood": "forest",
    "scrub": "forest",
    "basin": "water",
    "reservoir": "water",
    "salt_pond": "water",
    "wetland": "wetland",
    "marsh": "wetland",
    "reedbed": "wetland",
}

OSM_NATURAL_TO_CLASS: dict[str, str] = {
    "wood": "forest",
    "scrub": "forest",
    "water": "water",
    "wetland": "wetland",
    "marsh": "wetland",
}


@dataclass(frozen=True)
class LanduseFeature:
    source_id: str
    pilot_region: str
    landuse_class: str
    geometry: dict[str, Any]
    properties: dict[str, Any]


class CorineLanduseSettings(BaseSettings):
    """Configured Corine GeoJSON paths (optional when OSM Overpass is available)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    landuse_path: str | None = Field(default=None, validation_alias="CORINE_LANDUSE_PATH")
    nestos_path: str | None = Field(default=None, validation_alias="CORINE_NESTOS_PATH")
    sandanski_path: str | None = Field(default=None, validation_alias="CORINE_SANDANSKI_PATH")

    def path_for(self, region_id: str) -> Path | None:
        per = self.nestos_path if region_id == "nestos" else self.sandanski_path
        raw = per or self.landuse_path
        if not raw or not str(raw).strip():
            return None
        return Path(str(raw).strip())


@lru_cache
def get_corine_landuse_settings() -> CorineLanduseSettings:
    return CorineLanduseSettings()


def class_for_osm_tags(tags: dict[str, str]) -> str | None:
    """Map OSM tags to a coarse CORINE_CLASS_CODES key, or None if unknown."""
    landuse = (tags.get("landuse") or "").strip().lower()
    if landuse in OSM_LANDUSE_TO_CLASS:
        return OSM_LANDUSE_TO_CLASS[landuse]
    natural = (tags.get("natural") or "").strip().lower()
    if natural in OSM_NATURAL_TO_CLASS:
        return OSM_NATURAL_TO_CLASS[natural]
    return None


def _corine_path_error(region_id: str, path: Path | None) -> RuntimeError:
    if path is None:
        detail = (
            "set CORINE_LANDUSE_PATH or CORINE_<PILOT>_PATH, "
            "or ensure OSM Overpass is reachable for the landuse proxy fallback"
        )
    else:
        detail = f"path does not exist or is not readable: {path}"
    return RuntimeError(
        f"Corine land-use GeoJSON required for pilot region {region_id!r}; {detail}",
    )


def _landuse_from_corine_file(region_id: str, path: Path) -> list[LanduseFeature]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    feats = payload.get("features") or []
    out: list[LanduseFeature] = []
    for index, feat in enumerate(feats):
        props = feat.get("properties") or {}
        geom = feat.get("geometry")
        if not geom:
            continue
        landuse_class = str(props.get("class") or props.get("landuse_class") or "unknown")
        source_id = str(props.get("source_id") or f"{region_id}-corine-{index}")
        out.append(
            LanduseFeature(
                source_id=source_id,
                pilot_region=region_id,
                landuse_class=landuse_class,
                geometry=geom,
                properties={**props, "source": props.get("source") or "eea-corine"},
            ),
        )
    return out


def _ring_from_geometry(element: OsmElement) -> list[list[float]] | None:
    if len(element.geometry) < 3:
        return None
    coords = [[lon, lat] for lon, lat in element.geometry]
    if coords[0] != coords[-1]:
        coords.append(coords[0])
    if len(coords) < 4:
        return None
    return coords


def _feature_from_osm_element(region_id: str, element: OsmElement) -> LanduseFeature | None:
    cls = class_for_osm_tags(element.tags)
    if cls is None:
        return None
    ring = _ring_from_geometry(element)
    if ring is None:
        return None
    source_id = f"osm-{element.element_type}-{element.element_id}"
    return LanduseFeature(
        source_id=source_id,
        pilot_region=region_id,
        landuse_class=cls,
        geometry={"type": "Polygon", "coordinates": [ring]},
        properties={
            "class": cls,
            "code": CORINE_CLASS_CODES[cls],
            "source": "osm-landuse-proxy",
            "source_id": source_id,
            "landuse": element.tags.get("landuse"),
            "natural": element.tags.get("natural"),
        },
    )


async def _fetch_osm_landuse_for_region(region: PilotRegion) -> list[LanduseFeature]:
    bbox = GeoBBox(
        west=region.bbox.west,
        south=region.bbox.south,
        east=region.bbox.east,
        north=region.bbox.north,
    )
    result = await fetch_landuse_in_bbox(bbox)
    out: list[LanduseFeature] = []
    for element in result.elements:
        feat = _feature_from_osm_element(region.region_id, element)
        if feat is not None:
            out.append(feat)
    return out


def _landuse_from_osm(region: PilotRegion) -> list[LanduseFeature]:
    logger.info(
        "No Corine GeoJSON for %s; fetching OSM landuse proxy via Overpass",
        region.region_id,
    )
    features = asyncio.run(_fetch_osm_landuse_for_region(region))
    if not features:
        raise RuntimeError(
            f"OSM landuse proxy returned no polygons for pilot region {region.region_id!r}",
        )
    logger.info("Fetched %s OSM landuse polygons for %s", len(features), region.region_id)
    return features


def fetch_landuse_features() -> list[LanduseFeature]:
    """Return land-use polygons for all pilots (Corine file or OSM Overpass proxy)."""
    import time

    cfg = get_corine_landuse_settings()
    features: list[LanduseFeature] = []
    osm_calls = 0
    for region in PILOT_REGIONS:
        path = cfg.path_for(region.region_id)
        if path is not None and path.is_file():
            features.extend(_landuse_from_corine_file(region.region_id, path))
            continue
        if path is not None:
            # Explicit path set but missing — fail loudly rather than silent OSM swap.
            raise _corine_path_error(region.region_id, path)
        if osm_calls:
            time.sleep(10)
        features.extend(_landuse_from_osm(region))
        osm_calls += 1
    return features
