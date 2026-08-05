from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field


CAMS_FORECAST_DATASET = "cams-global-atmospheric-composition-forecasts"
PILOT_RETRIEVE_AREA: tuple[float, float, float, float] = (41.7, 23.0, 41.0, 25.0)
CAMS_FORECAST_CYCLES: tuple[int, ...] = (0, 12)
CAMS_FORECAST_TYPE = "forecast"
CAMS_DEFAULT_LEADTIME_HOUR = "0"
CAMS_PUBLICATION_LAG_DAYS = 1
# ECMWF/CAMS model level 1 is the top of the atmosphere; 137 is the surface layer.
CAMS_SURFACE_MODEL_LEVEL = "137"

PILOT_PARTICULATE_VARIABLES: tuple[str, ...] = (
    "particulate_matter_2.5um",
    "particulate_matter_10um",
)
PILOT_GAS_VARIABLES: tuple[str, ...] = (
    "nitrogen_dioxide",
    "ozone",
    "sulphur_dioxide",
)

METEOROLOGY_SURFACE_VARIABLES: tuple[str, ...] = (
    "2m_temperature",
    "10m_u_component_of_wind",
    "10m_v_component_of_wind",
)
# Relative humidity is pressure-level only on this ADS dataset (not model-level).
METEOROLOGY_PRESSURE_LEVEL_VARIABLES: tuple[str, ...] = (
    "relative_humidity",
)
CAMS_SURFACE_PRESSURE_LEVEL = "1000"
METEOROLOGY_VARIABLES: tuple[str, ...] = (
    *METEOROLOGY_SURFACE_VARIABLES,
    *METEOROLOGY_PRESSURE_LEVEL_VARIABLES,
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
    model_level: list[str] | None = None
    pressure_level: list[str] | None = None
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
        model_levels = self.model_level or self.level
        if model_levels:
            payload["model_level"] = model_levels
        if self.pressure_level:
            payload["pressure_level"] = self.pressure_level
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


def resolve_cams_forecast_slot(
    now: datetime | None = None,
    *,
    availability_lag_hours: int = 2,
) -> tuple[str, str]:
    """Return the latest likely-available CAMS forecast init (date ISO, time HH:MM UTC).

    The ADS retrieve API for this dataset only accepts ``type=forecast`` and
    init times ``00:00`` or ``12:00``. ``leadtime_hour=0`` then yields the
    assimilated state at that cycle (near-real-time snapshot).
    """
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    else:
        current = current.astimezone(UTC)

    cutoff = current - timedelta(hours=availability_lag_hours)
    slot_date = cutoff.date()
    slot_hour = cutoff.hour

    cycle_hour = CAMS_FORECAST_CYCLES[0]
    for candidate in reversed(CAMS_FORECAST_CYCLES):
        if slot_hour >= candidate:
            cycle_hour = candidate
            break
    else:
        slot_date = slot_date - timedelta(days=1)
        cycle_hour = CAMS_FORECAST_CYCLES[-1]

    latest_base_date = current.date() - timedelta(days=CAMS_PUBLICATION_LAG_DAYS)
    if slot_date > latest_base_date:
        slot_date = latest_base_date

    return slot_date.isoformat(), f"{cycle_hour:02d}:00"


def resolve_cams_analysis_slot(
    now: datetime | None = None,
    *,
    availability_lag_hours: int = 2,
) -> tuple[str, str]:
    """Backward-compatible alias for :func:`resolve_cams_forecast_slot`."""
    return resolve_cams_forecast_slot(
        now,
        availability_lag_hours=availability_lag_hours,
    )


def resolve_cams_forecast_slot_for_date(
    target_date: str | date,
    now: datetime | None = None,
) -> tuple[str, str]:
    """Map a pollution calendar day to a published CAMS forecast init date/time.

    ADS rejects forecast requests for base dates that are not yet published
    (typically today and yesterday depending on cycle). For those days, fall
    back to :func:`resolve_cams_forecast_slot`.
    """
    if isinstance(target_date, str):
        day = date.fromisoformat(target_date.split("/", maxsplit=1)[0])
    else:
        day = target_date

    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    else:
        current = current.astimezone(UTC)

    latest_base = current.date() - timedelta(days=CAMS_PUBLICATION_LAG_DAYS)
    if day > latest_base:
        return resolve_cams_forecast_slot(current)

    return day.isoformat(), "12:00"


def observed_at_from_request(request: CamsRetrieveRequest) -> datetime:
    """Build a UTC timestamp from the first date/time entry in a retrieve request."""
    date_value = request.date[0] if request.date else datetime.now(UTC).date().isoformat()
    time_value = request.time[0] if request.time else "12:00"
    date_part = date.fromisoformat(str(date_value).split("/", maxsplit=1)[0])
    hour_text, minute_text, *_ = f"{time_value}:00".split(":")
    return datetime(
        date_part.year,
        date_part.month,
        date_part.day,
        int(hour_text),
        int(minute_text),
        tzinfo=UTC,
    )


def _pilot_retrieve_request(
    *,
    variable: list[str],
    date: str | None,
    time: str | None,
    retrieval_type: str,
    model_level: list[str] | None = None,
    pressure_level: list[str] | None = None,
) -> CamsRetrieveRequest:
    if date is None or time is None:
        resolved_date, resolved_time = resolve_cams_forecast_slot()
        date = date or resolved_date
        time = time or resolved_time

    return CamsRetrieveRequest(
        dataset=CAMS_FORECAST_DATASET,
        variable=variable,
        date=[date],
        time=[time],
        type=[retrieval_type],
        leadtime_hour=[CAMS_DEFAULT_LEADTIME_HOUR],
        model_level=model_level,
        pressure_level=pressure_level,
        area=list(PILOT_RETRIEVE_AREA),
        data_format="netcdf_zip",
    )


def build_pilot_pollutant_requests(
    *,
    date: str | None = None,
    time: str | None = None,
    retrieval_type: str = CAMS_FORECAST_TYPE,
) -> list[CamsRetrieveRequest]:
    """ADS requests for pilot pollutants (split per ADS variable constraints)."""
    if date is None or time is None:
        resolved_date, resolved_time = resolve_cams_forecast_slot()
        date = date or resolved_date
        time = time or resolved_time

    return [
        _pilot_retrieve_request(
            variable=list(PILOT_PARTICULATE_VARIABLES),
            date=date,
            time=time,
            retrieval_type=retrieval_type,
        ),
        _pilot_retrieve_request(
            variable=list(PILOT_GAS_VARIABLES),
            date=date,
            time=time,
            retrieval_type=retrieval_type,
            model_level=[CAMS_SURFACE_MODEL_LEVEL],
        ),
    ]


def build_pilot_forecast_request(
    *,
    date: str | None = None,
    time: str | None = None,
    retrieval_type: str = CAMS_FORECAST_TYPE,
) -> CamsRetrieveRequest:
    """ADS request for pilot particulate matter (single valid ADS combination)."""
    return _pilot_retrieve_request(
        variable=list(PILOT_PARTICULATE_VARIABLES),
        date=date,
        time=time,
        retrieval_type=retrieval_type,
    )


def build_pilot_meteorology_requests(
    *,
    date: str | None = None,
    time: str | None = "12:00",
    retrieval_type: str = CAMS_FORECAST_TYPE,
) -> list[CamsRetrieveRequest]:
    """ADS requests for pilot meteorology (split per ADS variable constraints).

    Surface fields (2m temperature, 10m wind) do not take a vertical level.
    ``relative_humidity`` is pressure-level only on this dataset (use 1000 hPa
    near-surface); ``model_level`` is rejected by ADS for this variable.
    """
    if date is None or time is None:
        resolved_date, resolved_time = resolve_cams_forecast_slot()
        date = date or resolved_date
        time = time or resolved_time

    return [
        _pilot_retrieve_request(
            variable=list(METEOROLOGY_SURFACE_VARIABLES),
            date=date,
            time=time,
            retrieval_type=retrieval_type,
        ),
        _pilot_retrieve_request(
            variable=list(METEOROLOGY_PRESSURE_LEVEL_VARIABLES),
            date=date,
            time=time,
            retrieval_type=retrieval_type,
            pressure_level=[CAMS_SURFACE_PRESSURE_LEVEL],
        ),
    ]


def build_pilot_meteorology_request(
    *,
    date: str | None = None,
    time: str | None = "12:00",
    retrieval_type: str = CAMS_FORECAST_TYPE,
) -> CamsRetrieveRequest:
    """ADS request for pilot-region surface meteorology (temperature + wind).

    Prefer :func:`build_pilot_meteorology_requests` when relative humidity is needed.
    """
    return _pilot_retrieve_request(
        variable=list(METEOROLOGY_SURFACE_VARIABLES),
        date=date,
        time=time,
        retrieval_type=retrieval_type,
    )
