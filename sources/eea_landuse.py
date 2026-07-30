"""EEA CORINE / land-use reference polygons for pilot regions."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from sources.pilot_regions import PILOT_REGIONS


@dataclass(frozen=True)
class LanduseFeature:
    source_id: str
    pilot_region: str
    landuse_class: str
    geometry: dict[str, Any]
    properties: dict[str, Any]


class CorineLanduseSettings(BaseSettings):
    """Configured Corine GeoJSON paths (live data only — no synthetic polygons)."""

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


def _corine_path_error(region_id: str, path: Path | None) -> RuntimeError:
    if path is None:
        detail = "set CORINE_LANDUSE_PATH or CORINE_<PILOT>_PATH"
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


def fetch_landuse_features() -> list[LanduseFeature]:
    """Return land-use polygons for all pilot regions from configured Corine GeoJSON files."""
    cfg = get_corine_landuse_settings()
    features: list[LanduseFeature] = []
    for region in PILOT_REGIONS:
        path = cfg.path_for(region.region_id)
        if path is None or not path.is_file():
            raise _corine_path_error(region.region_id, path)
        features.extend(_landuse_from_corine_file(region.region_id, path))
    return features
