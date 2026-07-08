"""Extract nodes — CAMS atmospheric readings for pilot municipalities."""

from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from broker.extensions import CountryCode, PilotCase

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from sources.cams import cams_is_configured, fetch_pilot_meteorology, fetch_pilot_observations
from sources.cams.models import CamsObservation
from sources.cams.pilot import PILOT_SITES

logger = logging.getLogger(__name__)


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


def mock_cams_readings() -> list[CamsReading]:
    """Fixed mock readings aligned with geotwin_demo_entities pilot sites."""
    observed_at = datetime.now(UTC)
    mock_values = {
        "nestos-aq-001": (18.4, 28.0, 22.5, 48.0, 6.2, 42),
        "sandanski-aq-001": (22.1, 31.5, 19.8, 52.3, 7.1, 55),
    }
    readings: list[CamsReading] = []
    for site in PILOT_SITES:
        pilot_case, country_code = _PILOT_METADATA[site.site_id]
        pm25, pm10, no2, o3, so2, aqi = mock_values[site.site_id]
        readings.append(
            CamsReading(
                local_id=site.site_id,
                municipality=site.municipality,
                pilot_case=pilot_case,
                country_code=country_code,
                coordinates=(site.longitude, site.latitude),
                pm25=pm25,
                pm10=pm10,
                no2=no2,
                o3=o3,
                so2=so2,
                air_quality_index=aqi,
                observed_at=observed_at,
            ),
        )
    return readings


def mock_cams_weather_readings() -> list[CamsWeatherReading]:
    """Fixed mock meteorology aligned with geotwin_demo_entities weather sites."""
    observed_at = datetime.now(UTC)
    mock_values = {
        "nestos-aq-001": (24.5, 58.0, 2.4),
        "sandanski-aq-001": (26.8, 45.0, 1.8),
    }
    readings: list[CamsWeatherReading] = []
    for site in PILOT_SITES:
        pilot_case, country_code = _PILOT_METADATA[site.site_id]
        temperature, humidity, wind_speed = mock_values[site.site_id]
        readings.append(
            CamsWeatherReading(
                local_id=_weather_local_id(site.site_id),
                municipality=site.municipality,
                pilot_case=pilot_case,
                country_code=country_code,
                coordinates=(site.longitude, site.latitude),
                temperature=temperature,
                relative_humidity=humidity,
                wind_speed=wind_speed,
                observed_at=observed_at,
            ),
        )
    return readings


# Annual-mean baselines for time-varying synthetic backfill readings. Unlike the
# fixed mock values above, these are modulated by season/time-of-day so that
# historical backfill produces a varying time series (constant series collapse to
# all-zeros once StandardScaler is fit during dataset export).
_SYNTHETIC_AIR_QUALITY_BASE: dict[str, dict[str, float]] = {
    "nestos-aq-001": {"pm25": 18.0, "pm10": 28.0, "no2": 22.0, "o3": 48.0, "so2": 6.0},
    "sandanski-aq-001": {"pm25": 22.0, "pm10": 32.0, "no2": 20.0, "o3": 52.0, "so2": 7.0},
}

_SYNTHETIC_WEATHER_BASE: dict[str, dict[str, float]] = {
    "nestos-aq-001": {"temperature": 15.0, "relative_humidity": 62.0, "wind_speed": 2.4},
    "sandanski-aq-001": {"temperature": 16.5, "relative_humidity": 55.0, "wind_speed": 1.8},
}


def _seasonal_factor(observed_at: datetime) -> float:
    """Annual cycle: +1 in mid-winter, -1 in mid-summer."""
    day_of_year = observed_at.timetuple().tm_yday
    return math.cos(2 * math.pi * (day_of_year - 15) / 365.25)


def _diurnal_factor(observed_at: datetime) -> float:
    """Daily cycle: peaks in the afternoon (~15:00 UTC)."""
    hour = observed_at.hour + observed_at.minute / 60.0
    return math.sin(2 * math.pi * (hour - 9) / 24.0)


def _weekly_factor(observed_at: datetime) -> float:
    return math.sin(2 * math.pi * observed_at.weekday() / 7.0)


def _deterministic_noise(*keys: object) -> float:
    """Reproducible Gaussian noise keyed on site/pollutant/timestamp.

    Seeding on the timestamp keeps backfill idempotent: re-running (or resuming)
    a slot yields the same value instead of drifting.
    """
    rng = random.Random("|".join(str(key) for key in keys))
    return rng.gauss(0.0, 1.0)


def synthetic_cams_readings(observed_at: datetime) -> list[CamsReading]:
    """Time-varying synthetic air-quality readings for a historical backfill slot."""
    seasonal = _seasonal_factor(observed_at)
    diurnal = _diurnal_factor(observed_at)
    weekly = _weekly_factor(observed_at)
    stamp = observed_at.isoformat()

    readings: list[CamsReading] = []
    for site in PILOT_SITES:
        pilot_case, country_code = _PILOT_METADATA[site.site_id]
        base = _SYNTHETIC_AIR_QUALITY_BASE[site.site_id]

        # Particulates and NO2 rise in winter (heating) and overnight (inversion),
        # so they track +seasonal and -diurnal.
        pm25 = base["pm25"] * (1 + 0.35 * seasonal - 0.15 * diurnal + 0.06 * weekly)
        pm25 = max(1.0, pm25 + 2.5 * _deterministic_noise(site.site_id, "pm25", stamp))
        pm10 = max(1.0, base["pm10"] * (1 + 0.30 * seasonal) + pm25 * 0.25)
        no2 = base["no2"] * (1 + 0.25 * seasonal - 0.20 * diurnal + 0.08 * weekly)
        no2 = max(1.0, no2 + 1.8 * _deterministic_noise(site.site_id, "no2", stamp))
        # Ozone is photochemical: high in summer afternoons (opposite phase).
        o3 = base["o3"] * (1 - 0.25 * seasonal + 0.25 * diurnal)
        o3 = max(1.0, o3 + 2.0 * _deterministic_noise(site.site_id, "o3", stamp))
        so2 = max(0.1, base["so2"] * (1 + 0.20 * seasonal)
                  + 0.4 * _deterministic_noise(site.site_id, "so2", stamp))
        aqi = int(min(500, max(0, round(pm25 * 2.5))))

        readings.append(
            CamsReading(
                local_id=site.site_id,
                municipality=site.municipality,
                pilot_case=pilot_case,
                country_code=country_code,
                coordinates=(site.longitude, site.latitude),
                pm25=round(pm25, 2),
                pm10=round(pm10, 2),
                no2=round(no2, 2),
                o3=round(o3, 2),
                so2=round(so2, 2),
                air_quality_index=aqi,
                observed_at=observed_at,
            ),
        )
    return readings


def synthetic_cams_weather_readings(observed_at: datetime) -> list[CamsWeatherReading]:
    """Time-varying synthetic meteorology readings for a historical backfill slot."""
    seasonal = _seasonal_factor(observed_at)
    diurnal = _diurnal_factor(observed_at)
    stamp = observed_at.isoformat()

    readings: list[CamsWeatherReading] = []
    for site in PILOT_SITES:
        pilot_case, country_code = _PILOT_METADATA[site.site_id]
        base = _SYNTHETIC_WEATHER_BASE[site.site_id]

        temperature = (
            base["temperature"] - 10.0 * seasonal + 6.0 * diurnal
            + _deterministic_noise(site.site_id, "temperature", stamp)
        )
        humidity = base["relative_humidity"] + 12.0 * seasonal - 8.0 * diurnal
        humidity = min(98.0, max(15.0, humidity
                       + 2.0 * _deterministic_noise(site.site_id, "humidity", stamp)))
        wind_speed = max(
            0.1,
            base["wind_speed"] + 0.6 * _deterministic_noise(site.site_id, "wind", stamp),
        )

        readings.append(
            CamsWeatherReading(
                local_id=_weather_local_id(site.site_id),
                municipality=site.municipality,
                pilot_case=pilot_case,
                country_code=country_code,
                coordinates=(site.longitude, site.latitude),
                temperature=round(temperature, 2),
                relative_humidity=round(humidity, 2),
                wind_speed=round(wind_speed, 2),
                observed_at=observed_at,
            ),
        )
    return readings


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


def _fetch_live_weather_readings() -> list[CamsWeatherReading]:
    try:
        settings = get_pipeline_settings()
        rows = run_async(
            fetch_pilot_meteorology(
                poll_interval=settings.cams_poll_interval,
                timeout=settings.cams_poll_timeout,
            ),
        )
        readings = [_meteorology_row_to_reading(row) for row in rows]
        parsed = [reading for reading in readings if reading is not None]
        if parsed:
            return parsed
    except Exception as exc:
        logger.warning("CAMS meteorology fetch failed, using mock readings: %s", exc)
    return mock_cams_weather_readings()


def extract_cams_weather_readings() -> CamsWeatherReading:
    """Bonobo extract node: yield CAMS meteorology rows for pilot municipalities."""
    settings = get_pipeline_settings()
    if cams_is_configured() and not settings.cams_use_mock:
        readings = _fetch_live_weather_readings()
    else:
        readings = mock_cams_weather_readings()

    for reading in readings:
        yield reading


def extract_cams_ingestion_rows() -> CamsIngestionRow:
    """Yield air-quality and weather readings for the CAMS ingestion graph."""
    for reading in extract_cams_readings():
        yield CamsIngestionRow(kind="air_quality", payload=reading)
    for reading in extract_cams_weather_readings():
        yield CamsIngestionRow(kind="weather", payload=reading)


def _fetch_live_readings() -> list[CamsReading]:
    try:
        settings = get_pipeline_settings()
        observations = run_async(
            fetch_pilot_observations(
                poll_interval=settings.cams_poll_interval,
                timeout=settings.cams_poll_timeout,
            ),
        )
        return [_observation_to_reading(observation) for observation in observations]
    except Exception as exc:
        logger.warning("CAMS live fetch failed, using mock readings: %s", exc)
        return mock_cams_readings()


def extract_cams_readings() -> CamsReading:
    """Bonobo extract node: yield CAMS rows for Nestos and Sandanski."""
    settings = get_pipeline_settings()
    if cams_is_configured() and not settings.cams_use_mock:
        readings = _fetch_live_readings()
    else:
        readings = mock_cams_readings()

    for reading in readings:
        yield reading
