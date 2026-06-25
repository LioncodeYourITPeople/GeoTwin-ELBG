"""Extract nodes — CAMS atmospheric readings for pilot municipalities."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from broker.extensions import CountryCode, PilotCase

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from sources.cams import cams_is_configured, fetch_pilot_observations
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
    pm10: float
    no2: float
    o3: float
    so2: float
    air_quality_index: int
    observed_at: datetime


_PILOT_METADATA: dict[str, tuple[PilotCase, CountryCode]] = {
    "nestos-aq-001": (PilotCase.NESTOS, CountryCode.GR),
    "sandanski-aq-001": (PilotCase.SANDANSKI, CountryCode.BG),
}


def _observation_to_reading(observation: CamsObservation) -> CamsReading:
    pilot_case, country_code = _PILOT_METADATA[observation.site_id]
    return CamsReading(
        local_id=observation.site_id,
        municipality=observation.municipality,
        pilot_case=pilot_case,
        country_code=country_code,
        coordinates=(observation.longitude, observation.latitude),
        pm25=observation.pm25 or 0.0,
        pm10=observation.pm10 or 0.0,
        no2=observation.no2 or 0.0,
        o3=observation.o3 or 0.0,
        so2=observation.so2 or 0.0,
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
