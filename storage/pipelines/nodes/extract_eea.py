"""Extract nodes — EEA reference air-quality monitoring stations."""

from __future__ import annotations

from dataclasses import dataclass

from broker.extensions import CountryCode, PilotCase

from pipelines.async_bridge import run_async
from sources.config import get_eea_settings
from sources.eea import eea_is_configured, query_air_quality_stations
from sources.eea.models import EeaAirQualityStation
from sources.eea.service import haversine_km
from sources.pilot_regions import PILOT_COUNTRY_CODES, PILOT_REGIONS, PilotRegion


@dataclass(frozen=True)
class EeaStationReading:
    local_id: str
    station_id: str
    name: str
    municipality: str
    pilot_case: PilotCase
    country_code: CountryCode
    coordinates: tuple[float, float]


def _station_to_reading(
    station: EeaAirQualityStation,
    *,
    region: PilotRegion,
) -> EeaStationReading:
    safe_id = station.station_id.lower().replace(" ", "-")
    assert station.longitude is not None and station.latitude is not None
    return EeaStationReading(
        local_id=f"eea-{safe_id}",
        station_id=station.station_id,
        name=station.name or station.station_id,
        municipality=region.municipality,
        pilot_case=region.pilot_case,
        country_code=region.country_code,
        coordinates=(station.longitude, station.latitude),
    )


def _region_centroid(region: PilotRegion) -> tuple[float, float]:
    bbox = region.bbox
    return (
        (bbox.west + bbox.east) / 2.0,
        (bbox.south + bbox.north) / 2.0,
    )


def _nearest_station_for_region(
    region: PilotRegion,
    stations: list[EeaAirQualityStation],
    *,
    max_distance_km: float,
) -> EeaAirQualityStation | None:
    center_lon, center_lat = _region_centroid(region)
    best: tuple[float, EeaAirQualityStation] | None = None
    for station in stations:
        if station.longitude is None or station.latitude is None:
            continue
        distance = haversine_km(
            center_lon,
            center_lat,
            station.longitude,
            station.latitude,
        )
        if distance > max_distance_km:
            continue
        if best is None or distance < best[0]:
            best = (distance, station)
    return best[1] if best is not None else None


def _fetch_live_stations() -> list[EeaStationReading]:
    settings = get_eea_settings()
    result = run_async(
        query_air_quality_stations(
            None,
            countries=list(PILOT_COUNTRY_CODES),
            limit=2000,
        ),
    )
    if not result.stations:
        raise RuntimeError(
            "EEA stations MapServer returned no stations for countries "
            f"{', '.join(PILOT_COUNTRY_CODES)}",
        )

    readings: list[EeaStationReading] = []
    missing: list[str] = []
    for region in PILOT_REGIONS:
        station = _nearest_station_for_region(
            region,
            result.stations,
            max_distance_km=settings.max_station_distance_km,
        )
        if station is None:
            missing.append(region.region_id)
            continue
        readings.append(_station_to_reading(station, region=region))

    if missing:
        raise RuntimeError(
            "EEA MapServer has no monitoring stations within "
            f"{settings.max_station_distance_km:g} km of pilot(s): {', '.join(missing)}. "
            "Widen EEA_MAX_STATION_DISTANCE_KM or check EEA_STATIONS_QUERY_URL.",
        )
    return readings


def extract_eea_stations() -> EeaStationReading:
    """Bonobo extract node: yield nearest live EEA station per pilot region."""
    if not eea_is_configured():
        raise RuntimeError(
            "EEA client is not configured (set EEA_BASE_URL and EEA_STATIONS_QUERY_URL)",
        )

    for reading in _fetch_live_stations():
        yield reading
