"""OGC layer registry and GeoServer helpers."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlencode

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

OGC_LAYERS_PATH = Path(__file__).resolve().parent / "ogc_layers.yaml"


class OgcLayerSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    geoserver_url: str = Field(
        default="http://127.0.0.1:8081",
        validation_alias="GEOSERVER_URL",
    )
    geoserver_workspace: str = Field(
        default="geotwin",
        validation_alias="GEOSERVER_WORKSPACE",
    )
    api_public_url: str = Field(
        default="http://localhost:8000",
        validation_alias="API_PUBLIC_URL",
    )


class OgcLayerItem(BaseModel):
    id: str
    name: str
    title: str
    service: Literal["wms", "wfs"]
    pilot_region: str | None = None
    group: str
    style: str | None = None
    indicator: str | None = None
    typename: str | None = None


class OgcLayerGroup(BaseModel):
    id: str
    title: str
    layers: list[str]


class OgcLayerRegistry(BaseModel):
    workspace: str
    wms_path: str
    wfs_path: str
    layers: list[OgcLayerItem]
    layer_groups: list[OgcLayerGroup] = Field(default_factory=list)


@lru_cache
def get_ogc_settings() -> OgcLayerSettings:
    return OgcLayerSettings()


def load_ogc_registry(path: Path | None = None) -> OgcLayerRegistry:
    registry_path = path or OGC_LAYERS_PATH
    raw = yaml.safe_load(registry_path.read_text(encoding="utf-8"))
    return OgcLayerRegistry.model_validate(raw)


def geoserver_wms_url(
  layer_name: str,
  *,
  settings: OgcLayerSettings | None = None,
  registry: OgcLayerRegistry | None = None,
) -> str:
    cfg = settings or get_ogc_settings()
    reg = registry or load_ogc_registry()
    base = cfg.geoserver_url.rstrip("/")
    params = {
        "SERVICE": "WMS",
        "VERSION": "1.3.0",
        "REQUEST": "GetMap",
        "LAYERS": f"{reg.workspace}:{layer_name}",
        "CRS": "EPSG:3857",
        "BBOX": "{bbox-epsg-3857}",
        "WIDTH": "256",
        "HEIGHT": "256",
        "FORMAT": "image/png",
        "TRANSPARENT": "true",
    }
    return f"{base}{reg.wms_path}?{urlencode(params)}"


def geoserver_wfs_url(
    typename: str,
    *,
    settings: OgcLayerSettings | None = None,
    registry: OgcLayerRegistry | None = None,
    cql_filter: str | None = None,
) -> str:
    cfg = settings or get_ogc_settings()
    reg = registry or load_ogc_registry()
    base = cfg.geoserver_url.rstrip("/")
    params: dict[str, str] = {
        "SERVICE": "WFS",
        "VERSION": "2.0.0",
        "REQUEST": "GetFeature",
        "TYPENAMES": typename,
        "OUTPUTFORMAT": "application/json",
        "SRSNAME": "EPSG:4326",
    }
    if cql_filter:
        params["CQL_FILTER"] = cql_filter
    return f"{base}{reg.wfs_path}?{urlencode(params)}"


def layer_to_dict(layer: OgcLayerItem, *, settings: OgcLayerSettings | None = None) -> dict[str, Any]:
    cfg = settings or get_ogc_settings()
    reg = load_ogc_registry()
    payload: dict[str, Any] = layer.model_dump()
    if layer.service == "wms":
        payload["template_url"] = geoserver_wms_url(layer.name, settings=cfg, registry=reg)
    elif layer.typename:
        payload["template_url"] = geoserver_wfs_url(layer.typename, settings=cfg, registry=reg)
    payload["proxy_wms"] = (
        f"{cfg.api_public_url.rstrip('/')}/api/open/ogc/wms"
        f"?layers={reg.workspace}:{layer.name}"
    )
    return payload
