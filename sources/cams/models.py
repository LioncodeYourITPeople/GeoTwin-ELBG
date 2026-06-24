from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


CAMS_FORECAST_DATASET = "cams-global-atmospheric-composition-forecasts"

METEOROLOGY_VARIABLES: tuple[str, ...] = (
    "2m_temperature",
    "relative_humidity",
    "10m_u_component_of_wind",
    "10m_v_component_of_wind",
)


class CamsDataset(BaseModel):
    id: str
    title: str | None = None


class CamsRetrieveRequest(BaseModel):
    """ADS retrieve inputs for ``POST /retrieve/v1/processes/{dataset}/execution``."""

    dataset: str
    variable: list[str] = Field(default_factory=list)
    date: list[str] = Field(default_factory=list)
    time: list[str] = Field(default_factory=list)
    type: list[str] | None = None
    leadtime_hour: list[str] | None = None
    level: list[str] | None = None
    area: list[float] | None = None
    data_format: str = "netcdf_zip"
    extra: dict[str, Any] = Field(default_factory=dict)

    def to_ads_request(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"data_format": self.data_format}
        if self.variable:
            payload["variable"] = self.variable
        if self.date:
            payload["date"] = self.date
        if self.time:
            payload["time"] = self.time
        if self.type:
            payload["type"] = self.type
        if self.leadtime_hour:
            payload["leadtime_hour"] = self.leadtime_hour
        if self.level:
            payload["level"] = self.level
        if self.area:
            payload["area"] = self.area
        payload.update(self.extra)
        return payload


class CamsTask(BaseModel):
    task_id: str
    state: str
    dataset: str | None = None
    location: str | None = None
    error: str | None = None
    result: dict[str, Any] | None = None

    @property
    def is_complete(self) -> bool:
        return self.state in {"completed", "successful"}

    @property
    def is_failed(self) -> bool:
        return self.state in {"failed", "error", "aborted", "rejected"}


class CamsObservation(BaseModel):
    site_id: str
    municipality: str
    longitude: float
    latitude: float
    pm25: float | None = None
    pm10: float | None = None
    no2: float | None = None
    o3: float | None = None
    so2: float | None = None
    observed_at: datetime

    @property
    def air_quality_index(self) -> int:
        if self.pm25 is None:
            return 0
        return min(500, max(0, round(self.pm25 * 2.5)))


def build_pilot_forecast_request(
    *,
    date: str | None = None,
    time: str = "12:00",
) -> CamsRetrieveRequest:
    """ADS request for Nestos + Sandanski pilot bounding box."""
    if date is None:
        date = datetime.now().astimezone().date().isoformat()

    return CamsRetrieveRequest(
        dataset=CAMS_FORECAST_DATASET,
        variable=[
            "particulate_matter_2.5um",
            "particulate_matter_10um",
            "nitrogen_dioxide",
            "ozone",
            "sulphur_dioxide",
        ],
        date=[date],
        time=[time],
        type=["forecast"],
        leadtime_hour=["0"],
        area=[41.7, 23.0, 41.0, 25.0],
        data_format="netcdf_zip",
    )


def build_pilot_meteorology_request(
    *,
    date: str | None = None,
    time: str = "12:00",
) -> CamsRetrieveRequest:
    """ADS request for pilot-region meteorology (temperature, humidity, wind)."""
    if date is None:
        date = datetime.now().astimezone().date().isoformat()

    return CamsRetrieveRequest(
        dataset=CAMS_FORECAST_DATASET,
        variable=list(METEOROLOGY_VARIABLES),
        date=[date],
        time=[time],
        type=["forecast"],
        leadtime_hour=["0"],
        area=[41.7, 23.0, 41.0, 25.0],
        data_format="netcdf_zip",
    )
