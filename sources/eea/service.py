from __future__ import annotations

import math
from typing import Any

from sources.client import create_http_client, get_json
from sources.config import EeaSettings, get_eea_settings
from sources.eea.models import EeaAirQualityStation, EeaQueryResult
from sources.exceptions import SourceNotConfiguredError, SourceOperationError
from sources.models import GeoBBox

SOURCE_NAME = "EEA"


def eea_is_configured(settings: EeaSettings | None = None) -> bool:
    return (settings or get_eea_settings()).is_configured


def _require_configured(settings: EeaSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError(
            "EEA is not configured (set EEA_BASE_URL and EEA_STATIONS_QUERY_URL)",
        )


def _feature_to_station(feature: dict[str, Any]) -> EeaAirQualityStation | None:
    attributes = feature.get("attributes") if isinstance(feature.get("attributes"), dict) else {}
    geometry = feature.get("geometry") if isinstance(feature.get("geometry"), dict) else {}

    longitude = geometry.get("x")
    latitude = geometry.get("y")
    if longitude is None or latitude is None:
        return None

    eoi = attributes.get("AirQualityStationEoICode")
    station_urn = attributes.get("AirQualityStation")
    name = attributes.get("AQStationName") or attributes.get("AirQualityStation")
    station_id = str(eoi or station_urn or attributes.get("OBJECTID") or "").strip()
    if not station_id:
        return None

    return EeaAirQualityStation(
        station_id=station_id,
        name=str(name) if name else station_id,
        longitude=float(longitude),
        latitude=float(latitude),
        attributes={
            **attributes,
            "countryCode": attributes.get("CountryCode"),
            "country": attributes.get("Country"),
            "stationClass": attributes.get("stationClass"),
        },
    )


async def query_air_quality_stations(
    bbox: GeoBBox | None = None,
    *,
    countries: list[str] | None = None,
    limit: int = 100,
    settings: EeaSettings | None = None,
) -> EeaQueryResult:
    """Fetch EEA monitoring stations with coordinates from the spatial MapServer.

    The downloads-API ``/City/GetCountryCitySpos`` endpoint only returns
    ``{pk, localid}`` and cannot support pilot spatial filtering. Station
    geometries come from EEA's AirQualityDownloadServiceEUMonitoringStations
    ArcGIS layer instead.
    """
    cfg = settings or get_eea_settings()
    _require_configured(cfg)

    where_parts: list[str] = ["1=1"]
    if countries:
        quoted = ", ".join(f"'{code}'" for code in countries)
        where_parts.append(f"CountryCode IN ({quoted})")

    params: dict[str, Any] = {
        "where": " AND ".join(where_parts),
        "outFields": "*",
        "returnGeometry": "true",
        "outSR": "4326",
        "f": "json",
        "resultRecordCount": str(max(1, limit)),
    }
    if bbox is not None:
        params.update(
            {
                "geometry": f"{bbox.west},{bbox.south},{bbox.east},{bbox.north}",
                "geometryType": "esriGeometryEnvelope",
                "inSR": "4326",
                "spatialRel": "esriSpatialRelIntersects",
            },
        )

    async with create_http_client(timeout=cfg.timeout) as client:
        payload = await get_json(
            client,
            cfg.stations_query_url,
            source_name=SOURCE_NAME,
            params=params,
        )

    if not isinstance(payload, dict):
        raise SourceOperationError(
            f"{SOURCE_NAME} stations query returned unexpected payload type",
        )
    if payload.get("error"):
        raise SourceOperationError(
            f"{SOURCE_NAME} stations query failed: {payload['error']}",
        )

    features = payload.get("features") or []
    stations: list[EeaAirQualityStation] = []
    for feature in features:
        if not isinstance(feature, dict):
            continue
        station = _feature_to_station(feature)
        if station is not None:
            stations.append(station)

    return EeaQueryResult(
        stations=stations[:limit],
        exceeded_transfer_limit=bool(payload.get("exceededTransferLimit")),
    )


def haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Great-circle distance in kilometres."""
    radius = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * radius * math.asin(math.sqrt(a))


async def ping_eea(settings: EeaSettings | None = None) -> None:
    cfg = settings or get_eea_settings()
    _require_configured(cfg)

    # Lightweight spatial ping: one station record from the MapServer.
    async with create_http_client(timeout=cfg.timeout) as client:
        await get_json(
            client,
            cfg.stations_query_url,
            source_name=SOURCE_NAME,
            params={
                "where": "1=1",
                "outFields": "OBJECTID",
                "returnGeometry": "false",
                "f": "json",
                "resultRecordCount": "1",
            },
        )
