"""Extract nodes — mock CAMS atmospheric readings for pilot municipalities."""

from dataclasses import dataclass
from datetime import UTC, datetime

from broker.extensions import CountryCode, PilotCase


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


def mock_cams_readings() -> list[CamsReading]:
    """Fixed mock readings aligned with geotwin_demo_entities pilot sites."""
    observed_at = datetime.now(UTC)
    return [
        CamsReading(
            local_id="nestos-aq-001",
            municipality="Nestos",
            pilot_case=PilotCase.NESTOS,
            country_code=CountryCode.GR,
            coordinates=(24.692, 41.129),
            pm25=18.4,
            pm10=28.0,
            no2=22.5,
            o3=48.0,
            so2=6.2,
            air_quality_index=42,
            observed_at=observed_at,
        ),
        CamsReading(
            local_id="sandanski-aq-001",
            municipality="Sandanski",
            pilot_case=PilotCase.SANDANSKI,
            country_code=CountryCode.BG,
            coordinates=(23.271, 41.567),
            pm25=22.1,
            pm10=31.5,
            no2=19.8,
            o3=52.3,
            so2=7.1,
            air_quality_index=55,
            observed_at=observed_at,
        ),
    ]


def extract_cams_readings() -> CamsReading:
    """Bonobo extract node: yield mock CAMS-like rows for Nestos and Sandanski."""
    for reading in mock_cams_readings():
        yield reading
