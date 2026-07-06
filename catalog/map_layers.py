"""Map layer registry for native PostGIS / COG publication."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

MAP_LAYERS_PATH = Path(__file__).resolve().parent / "map_layers.yaml"

MapLayerKind = Literal["vector_reference", "vector_points", "raster_cog"]
MapGeometryKind = Literal["line", "polygon", "point"]


class MapLayerSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_public_url: str = Field(
        default="http://localhost:8000",
        validation_alias="API_PUBLIC_URL",
    )


class MapLayerItem(BaseModel):
    id: str
    title: str
    kind: MapLayerKind
    group: str
    pilot_region: str | None = None
    source: str | None = None
    geometry: MapGeometryKind | None = None
    filter: dict[str, str] | None = None
    indicator: str | None = None
    style: str | None = None


class MapLayerGroup(BaseModel):
    id: str
    title: str
    layers: list[str]


class MapLayerRegistry(BaseModel):
    layers: list[MapLayerItem]
    layer_groups: list[MapLayerGroup] = Field(default_factory=list)


@lru_cache
def get_map_layer_settings() -> MapLayerSettings:
    return MapLayerSettings()


def load_map_registry(path: Path | None = None) -> MapLayerRegistry:
    registry_path = path or MAP_LAYERS_PATH
    raw = yaml.safe_load(registry_path.read_text(encoding="utf-8"))
    return MapLayerRegistry.model_validate(raw)


def get_map_layer(layer_id: str, *, registry: MapLayerRegistry | None = None) -> MapLayerItem | None:
    reg = registry or load_map_registry()
    for layer in reg.layers:
        if layer.id == layer_id:
            return layer
    return None


def layer_to_dict(layer: MapLayerItem, *, settings: MapLayerSettings | None = None) -> dict[str, Any]:
    cfg = settings or get_map_layer_settings()
    base = cfg.api_public_url.rstrip("/")
    payload: dict[str, Any] = layer.model_dump()
    if layer.kind in ("vector_reference", "vector_points"):
        payload["geojson_url"] = f"{base}/api/open/map/vectors/{layer.id}"
    elif layer.kind == "raster_cog":
        payload["tiles_url_template"] = (
            f"{base}/api/open/map/raster/{{layer_id}}/tiles/{{z}}/{{x}}/{{y}}.png"
        )
    return payload
