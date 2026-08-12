"""EEA pollutant measurement models and download helpers."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class EeaMeasurement(BaseModel):
    """One pollutant observation at an EEA monitoring station."""

    station_id: str
    pollutant: str
    value: float
    unit: str = "ug/m3"
    observed_at: datetime
    longitude: float | None = None
    latitude: float | None = None
    country_code: str | None = None
    attributes: dict = Field(default_factory=dict)


POLLUTANT_NAME_MAP: dict[str, str] = {
    "PM2.5": "pm25",
    "PM25": "pm25",
    "pm2.5": "pm25",
    "pm25": "pm25",
    "NO2": "no2",
    "no2": "no2",
    "PM10": "pm10",
    "pm10": "pm10",
    "O3": "o3",
    "o3": "o3",
    "SO2": "so2",
    "so2": "so2",
}


def normalize_pollutant(name: str) -> str | None:
    return POLLUTANT_NAME_MAP.get(str(name).strip()) or POLLUTANT_NAME_MAP.get(
        str(name).strip().upper(),
    )
