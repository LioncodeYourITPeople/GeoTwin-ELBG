"""Extract nodes — EEA reference air-quality monitoring stations."""

from __future__ import annotations

from dataclasses import dataclass

from broker.extensions import CountryCode, PilotCase

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from sources.eea import eea_is_configured, query_air_quality_stations
from sources.eea.models import EeaAirQualityStation
from sources.pilot_regions import PILOT_BBOX, PILOT_COUNTRY_CODES, PILOT_REGIONS


@dataclass(frozen=True)
class EeaStationReading:
    local_id: str
    station_id: str
    name: str
    municipality: str
    pilot_case: PilotCase
    country_code: CountryCode
    coordinates: tuple[float, float]


def _station_coordinates(station: EeaAirQualityStation) -> tuple[float, float] | None:
    attrs = station.attributes
    for lat_key, lon_key in (
        ("latitude", "longitude"),
        ("lat", "lon"),
        ("y", "x"),
    ):
        lat = attrs.get(lat_key)
        lon = attrs.get(lon_key)
        if lat is not None and lon is not None:
            return float(lon), float(lat)

    if station.latitude is not None and station.longitude is not None:
        return station.longitude, station.latitude
    return None


def _region_for_coordinates(coordinates: tuple[float, float]) -> tuple[str, PilotCase, CountryCode] | None:
    lon, lat = coordinates
    for region in PILOT_REGIONS:
        bbox = region.bbox
        if bbox.west <= lon <= bbox.east and bbox.south <= lat <= bbox.north:
            return region.municipality, region.pilot_case, region.country_code
    return None


def _station_to_reading(
    station: EeaAirQualityStation,
    *,
    municipality: str,
    pilot_case: PilotCase,
    country_code: CountryCode,
    coordinates: tuple[float, float],
) -> EeaStationReading:
    safe_id = station.station_id.lower().replace(" ", "-")
    return EeaStationReading(
        local_id=f"eea-{safe_id}",
        station_id=station.station_id,
        name=station.name or station.station_id,
        municipality=municipality,
        pilot_case=pilot_case,
        country_code=country_code,
        coordinates=coordinates,
    )


def mock_eea_stations() -> list[EeaStationReading]:
    """Fixed reference stations for pilot validation when EEA API is unavailable."""
    return [
        EeaStationReading(
            local_id="eea-nestos-ref-001",
            station_id="SPO-GR0001A_00001_100",
            name="Nestos reference monitoring station",
            municipality="Nestos",
            pilot_case=PilotCase.NESTOS,
            country_code=CountryCode.GR,
            coordinates=(24.700, 41.130),
        ),
        EeaStationReading(
            local_id="eea-sandanski-ref-001",
            station_id="SPO-BG0001A_00001_100",
            name="Sandanski reference monitoring station",
            municipality="Sandanski",
            pilot_case=PilotCase.SANDANSKI,
            country_code=CountryCode.BG,
            coordinates=(23.280, 41.560),
        ),
    ]


def _fetch_live_stations() -> list[EeaStationReading]:
    try:
        result = run_async(
            query_air_quality_stations(
                PILOT_BBOX,
                countries=list(PILOT_COUNTRY_CODES),
                limit=200,
            ),
        )
        readings: list[EeaStationReading] = []
        for station in result.stations:
            coordinates = _station_coordinates(station)
            if coordinates is None:
                continue
            region = _region_for_coordinates(coordinates)
            if region is None:
                continue
            municipality, pilot_case, country_code = region
            readings.append(
                _station_to_reading(
                    station,
                    municipality=municipality,
                    pilot_case=pilot_case,
                    country_code=country_code,
                    coordinates=coordinates,
                ),
            )
        return readings
    except Exception:
        return mock_eea_stations()


def extract_eea_stations() -> EeaStationReading:
    """Bonobo extract node: yield EEA reference stations in pilot regions."""
    settings = get_pipeline_settings()
    if eea_is_configured() and not settings.eea_use_mock:
        readings = _fetch_live_stations()
        if not readings:
            readings = mock_eea_stations()
    else:
        readings = mock_eea_stations()

    for reading in readings:
        yield reading
