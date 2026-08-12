from __future__ import annotations

import io
import logging
import math
from datetime import UTC, datetime, timedelta
from typing import Any

import pandas as pd

from sources.client import create_http_client, get_json
from sources.config import EeaSettings, get_eea_settings
from sources.eea.measurements import EeaMeasurement, normalize_pollutant
from sources.eea.models import EeaAirQualityStation, EeaQueryResult
from sources.exceptions import SourceNotConfiguredError, SourceOperationError
from sources.models import GeoBBox

SOURCE_NAME = "EEA"
logger = logging.getLogger(__name__)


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


def _station_matches(sampling_point: str, station_ids: set[str]) -> str | None:
    """Return the matching station_id if Samplingpoint refers to one of them."""
    token = str(sampling_point).strip().upper()
    if not token:
        return None
    compact_token = "".join(ch for ch in token if ch.isalnum())
    for station_id in station_ids:
        sid = station_id.strip().upper()
        if not sid:
            continue
        compact_sid = "".join(ch for ch in sid if ch.isalnum())
        if (
            sid == token
            or sid in token
            or token.endswith(sid)
            or token.endswith(f"_{sid}")
            or (compact_sid and compact_sid in compact_token)
        ):
            return station_id
    return None


def parse_measurement_parquet(
    frame: pd.DataFrame,
    *,
    station_ids: set[str],
    station_coords: dict[str, tuple[float, float]] | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[EeaMeasurement]:
    """Parse an EEA downloads-API parquet frame into measurements."""
    if frame.empty:
        return []

    columns = {str(c).lower(): c for c in frame.columns}
    sampling_col = columns.get("samplingpoint") or columns.get("sampling_point")
    pollutant_col = columns.get("pollutant")
    value_col = columns.get("value")
    start_col = columns.get("start") or columns.get("datetime") or columns.get("end")
    unit_col = columns.get("unit")
    if sampling_col is None or pollutant_col is None or value_col is None or start_col is None:
        raise SourceOperationError(
            f"{SOURCE_NAME} parquet missing required columns "
            f"(have={list(frame.columns)})",
        )

    coords = station_coords or {}
    rows: list[EeaMeasurement] = []
    for data in frame.to_dict(orient="records"):
        matched = _station_matches(str(data.get(sampling_col, "")), station_ids)
        if matched is None:
            continue
        pollutant = normalize_pollutant(str(data.get(pollutant_col, "")))
        if pollutant is None:
            continue
        raw_value = data.get(value_col)
        if raw_value is None or (isinstance(raw_value, float) and math.isnan(raw_value)):
            continue
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(value):
            continue

        observed_raw = data.get(start_col)
        observed_at = pd.to_datetime(observed_raw, utc=True, errors="coerce")
        if pd.isna(observed_at):
            continue
        observed_dt = observed_at.to_pydatetime()
        if observed_dt.tzinfo is None:
            observed_dt = observed_dt.replace(tzinfo=UTC)
        if start is not None and observed_dt < start:
            continue
        if end is not None and observed_dt > end:
            continue

        lon, lat = coords.get(matched, (None, None))
        unit = str(data.get(unit_col) or "ug/m3")
        rows.append(
            EeaMeasurement(
                station_id=matched,
                pollutant=pollutant,
                value=value,
                unit=unit,
                observed_at=observed_dt,
                longitude=lon,
                latitude=lat,
                attributes={"samplingPoint": str(data.get(sampling_col, ""))},
            ),
        )
    return rows


def _iter_parquet_frames_from_zip(payload: bytes) -> list[pd.DataFrame]:
    import zipfile

    frames: list[pd.DataFrame] = []
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        for name in archive.namelist():
            if not name.lower().endswith((".parquet", ".pq")):
                continue
            with archive.open(name) as handle:
                frames.append(pd.read_parquet(io.BytesIO(handle.read())))
    if not frames and payload[:4] == b"PAR1":
        frames.append(pd.read_parquet(io.BytesIO(payload)))
    return frames


async def query_station_measurements(
    station_ids: list[str],
    *,
    countries: list[str],
    pollutants: list[str] | None = None,
    lookback_hours: int | None = None,
    station_coords: dict[str, tuple[float, float]] | None = None,
    settings: EeaSettings | None = None,
) -> list[EeaMeasurement]:
    """Download recent pollutant series for the given EEA station EoI codes.

    Uses the EEA Air Quality Downloads API ``ParquetFile`` endpoint with a
    short lookback window. Rows are filtered to ``station_ids`` via Samplingpoint.
    """
    cfg = settings or get_eea_settings()
    _require_configured(cfg)
    if not station_ids:
        return []
    if not countries:
        raise ValueError("countries is required for EEA measurement download")

    hours = lookback_hours if lookback_hours is not None else cfg.measurements_lookback_hours
    end = datetime.now(UTC)
    start = end - timedelta(hours=max(1, hours))
    wanted = pollutants or ["PM2.5", "NO2"]
    station_set = {str(s).strip() for s in station_ids if str(s).strip()}

    body = {
        "countries": list(countries),
        "cities": [],
        "pollutants": list(wanted),
        "dataset": int(cfg.default_dataset),
        "dateTimeStart": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dateTimeEnd": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "aggregationType": "hour",
        "source": "GeoTwin-ELBG",
    }
    path = cfg.parquet_download_path if cfg.parquet_download_path.startswith("/") else f"/{cfg.parquet_download_path}"
    base = cfg.base_url.rstrip("/")

    async with create_http_client(base_url=base, timeout=max(cfg.timeout, 120.0)) as client:
        response = await client.post(path, json=body)
        if response.status_code >= 400 and response.status_code != 206:
            raise SourceOperationError(
                f"{SOURCE_NAME} ParquetFile failed ({response.status_code}): "
                f"{response.text[:300]}",
                status_code=response.status_code,
            )
        payload = response.content

    if not payload:
        logger.warning("EEA ParquetFile returned empty body for countries=%s", countries)
        return []

    try:
        frames = _iter_parquet_frames_from_zip(payload)
    except Exception as exc:
        raise SourceOperationError(
            f"{SOURCE_NAME} failed to parse ParquetFile response: {exc}",
        ) from exc

    measurements: list[EeaMeasurement] = []
    for frame in frames:
        measurements.extend(
            parse_measurement_parquet(
                frame,
                station_ids=station_set,
                station_coords=station_coords,
                start=start,
                end=end,
            ),
        )
    logger.info(
        "EEA measurements: %d rows for %d station(s) over %dh",
        len(measurements),
        len(station_set),
        hours,
    )
    return measurements
