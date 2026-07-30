"""Extract nodes — CAMS atmospheric readings for pilot municipalities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from broker.extensions import CountryCode, PilotCase

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from sources.cams import cams_is_configured, fetch_pilot_meteorology, fetch_pilot_observations
from sources.cams.models import CamsObservation
from sources.cams.pilot import PILOT_SITES


@dataclass(frozen=True)
class CamsReading:
    local_id: str
    municipality: str
    pilot_case: PilotCase
    country_code: CountryCode
    coordinates: tuple[float, float]
    pm25: float
    pm10: float | None
    no2: float | None
    o3: float | None
    so2: float | None
    air_quality_index: int
    observed_at: datetime


@dataclass(frozen=True)
class CamsWeatherReading:
    local_id: str
    municipality: str
    pilot_case: PilotCase
    country_code: CountryCode
    coordinates: tuple[float, float]
    temperature: float
    relative_humidity: float
    wind_speed: float
    observed_at: datetime


@dataclass(frozen=True)
class CamsIngestionRow:
    kind: Literal["air_quality", "weather"]
    payload: CamsReading | CamsWeatherReading


_PILOT_METADATA: dict[str, tuple[PilotCase, CountryCode]] = {
    "nestos-aq-001": (PilotCase.NESTOS, CountryCode.GR),
    "sandanski-aq-001": (PilotCase.SANDANSKI, CountryCode.BG),
}

_WEATHER_LOCAL_IDS: dict[str, str] = {
    "nestos-aq-001": "nestos-weather-001",
    "sandanski-aq-001": "sandanski-weather-001",
}


def _weather_local_id(site_id: str) -> str:
    return _WEATHER_LOCAL_IDS.get(site_id, site_id.replace("-aq-", "-weather-"))


def _observation_to_reading(observation: CamsObservation) -> CamsReading:
    pilot_case, country_code = _PILOT_METADATA[observation.site_id]
    return CamsReading(
        local_id=observation.site_id,
        municipality=observation.municipality,
        pilot_case=pilot_case,
        country_code=country_code,
        coordinates=(observation.longitude, observation.latitude),
        pm25=observation.pm25 if observation.pm25 is not None else 0.0,
        pm10=observation.pm10,
        no2=observation.no2,
        o3=observation.o3,
        so2=observation.so2,
        air_quality_index=observation.air_quality_index,
        observed_at=observation.observed_at,
    )


def _meteorology_row_to_reading(row: dict[str, Any]) -> CamsWeatherReading | None:
    site_id = row.get("site_id")
    if not isinstance(site_id, str) or site_id not in _PILOT_METADATA:
        return None

    pilot_case, country_code = _PILOT_METADATA[site_id]
    observed_at = row.get("observed_at")
    if not isinstance(observed_at, datetime):
        observed_at = datetime.now(UTC)

    temperature = row.get("temperature")
    humidity = row.get("relative_humidity")
    wind_speed = row.get("wind_speed")
    if temperature is None or humidity is None or wind_speed is None:
        return None

    longitude = row.get("longitude")
    latitude = row.get("latitude")
    if not isinstance(longitude, (int, float)) or not isinstance(latitude, (int, float)):
        longitude, latitude = next(
            (site.longitude, site.latitude)
            for site in PILOT_SITES
            if site.site_id == site_id
        )

    return CamsWeatherReading(
        local_id=_weather_local_id(site_id),
        municipality=str(
            row.get("municipality")
            or next(site.municipality for site in PILOT_SITES if site.site_id == site_id),
        ),
        pilot_case=pilot_case,
        country_code=country_code,
        coordinates=(float(longitude), float(latitude)),
        temperature=float(temperature),
        relative_humidity=float(humidity),
        wind_speed=float(wind_speed),
        observed_at=observed_at,
    )


def _require_cams() -> None:
    if not cams_is_configured():
        raise RuntimeError(
            "CAMS ADS client is not configured (set CAMS_API_KEY)",
        )


def _fetch_live_weather_readings() -> list[CamsWeatherReading]:
    settings = get_pipeline_settings()
    rows = run_async(
        fetch_pilot_meteorology(
            poll_interval=settings.cams_poll_interval,
            timeout=settings.cams_poll_timeout,
        ),
    )
    readings = [_meteorology_row_to_reading(row) for row in rows]
    parsed = [reading for reading in readings if reading is not None]
    if not parsed:
        raise RuntimeError("CAMS meteorology fetch returned no usable pilot readings")
    return parsed


def extract_cams_weather_readings() -> CamsWeatherReading:
    """Bonobo extract node: yield CAMS meteorology rows for pilot municipalities."""
    _require_cams()
    for reading in _fetch_live_weather_readings():
        yield reading


def extract_cams_ingestion_rows() -> CamsIngestionRow:
    """Yield air-quality and weather readings for the CAMS ingestion graph."""
    for reading in extract_cams_readings():
        yield CamsIngestionRow(kind="air_quality", payload=reading)
    for reading in extract_cams_weather_readings():
        yield CamsIngestionRow(kind="weather", payload=reading)


def _fetch_live_readings() -> list[CamsReading]:
    settings = get_pipeline_settings()
    observations = run_async(
        fetch_pilot_observations(
            poll_interval=settings.cams_poll_interval,
            timeout=settings.cams_poll_timeout,
        ),
    )
    readings = [_observation_to_reading(observation) for observation in observations]
    if not readings:
        raise RuntimeError("CAMS air-quality fetch returned no pilot observations")
    return readings


def extract_cams_readings() -> CamsReading:
    """Bonobo extract node: yield CAMS rows for Nestos and Sandanski."""
    _require_cams()
    for reading in _fetch_live_readings():
        yield reading
