from __future__ import annotations

from typing import Any

from sources.client import create_http_client, get_json
from sources.config import EeaSettings, get_eea_settings
from sources.eea.models import EeaAirQualityStation, EeaQueryResult
from sources.exceptions import SourceNotConfiguredError
from sources.models import GeoBBox

SOURCE_NAME = "EEA"


def eea_is_configured(settings: EeaSettings | None = None) -> bool:
    return (settings or get_eea_settings()).is_configured


def _require_configured(settings: EeaSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError("EEA is not configured (set EEA_BASE_URL)")


def _layer_path(settings: EeaSettings) -> str:
    return f"/{settings.air_quality_layer.strip('/')}"


def _feature_to_station(feature: dict[str, Any]) -> EeaAirQualityStation:
    attrs = feature.get("attributes") or {}
    geometry = feature.get("geometry") or {}
    x = geometry.get("x")
    y = geometry.get("y")
    station_id = str(attrs.get("stationID") or attrs.get("station_id") or feature.get("id") or "")
    return EeaAirQualityStation(
        station_id=station_id,
        name=attrs.get("stationName") or attrs.get("station_name"),
        pollutant=attrs.get("pollutant") or attrs.get("Pollutant"),
        value=_as_float(attrs.get("value") or attrs.get("Value")),
        unit=attrs.get("unit") or attrs.get("Unit"),
        observation_time=attrs.get("observationDate") or attrs.get("datetime"),
        longitude=float(x) if x is not None else None,
        latitude=float(y) if y is not None else None,
        attributes=attrs,
    )


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


async def query_air_quality_stations(
    bbox: GeoBBox,
    *,
    limit: int = 100,
    settings: EeaSettings | None = None,
) -> EeaQueryResult:
    cfg = settings or get_eea_settings()
    _require_configured(cfg)

    params = {
        "where": "1=1",
        "geometry": (
            f"{bbox.west},{bbox.south},{bbox.east},{bbox.north}"
        ),
        "geometryType": "esriGeometryEnvelope",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "*",
        "returnGeometry": "true",
        "f": "json",
        "resultRecordCount": limit,
    }

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        payload = await get_json(
            client,
            f"{_layer_path(cfg)}/query",
            source_name=SOURCE_NAME,
            params=params,
        )

    features = payload.get("features") if isinstance(payload, dict) else []
    stations = [
        _feature_to_station(feature)
        for feature in features or []
        if isinstance(feature, dict)
    ]
    return EeaQueryResult(
        stations=stations,
        exceeded_transfer_limit=bool(payload.get("exceededTransferLimit")),
    )


async def ping_eea(settings: EeaSettings | None = None) -> None:
    cfg = settings or get_eea_settings()
    _require_configured(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        await get_json(
            client,
            f"{_layer_path(cfg)}",
            source_name=SOURCE_NAME,
            params={"f": "json"},
        )
