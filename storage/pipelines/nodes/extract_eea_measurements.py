"""Extract nodes — EEA pollutant measurement time series."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from broker.extensions import CountryCode, PilotCase

from pipelines.async_bridge import run_async
from pipelines.nodes.extract_eea import (
    EeaStationReading,
    _fetch_live_stations,
)
from sources.config import get_eea_settings
from sources.eea import eea_is_configured, query_station_measurements
from sources.pilot_regions import PILOT_COUNTRY_CODES


@dataclass(frozen=True)
class EeaMeasurementReading:
    local_id: str
    station_id: str
    name: str
    municipality: str
    pilot_case: PilotCase
    country_code: CountryCode
    coordinates: tuple[float, float]
    observed_at: datetime
    pm25: float | None = None
    no2: float | None = None
    pm10: float | None = None
    o3: float | None = None
    so2: float | None = None

    @property
    def air_quality_index(self) -> int:
        pm25 = self.pm25 if self.pm25 is not None else 0.0
        return int(min(500, max(0, round(pm25 * 2.5))))


def _group_measurements(
    stations: list[EeaStationReading],
) -> list[EeaMeasurementReading]:
    settings = get_eea_settings()
    station_ids = [s.station_id for s in stations]
    station_by_id = {s.station_id: s for s in stations}
    coords = {s.station_id: s.coordinates for s in stations}

    measurements = run_async(
        query_station_measurements(
            station_ids,
            countries=list(PILOT_COUNTRY_CODES),
            pollutants=["PM2.5", "NO2", "PM10"],
            lookback_hours=settings.measurements_lookback_hours,
            station_coords=coords,
        ),
    )
    if not measurements:
        raise RuntimeError(
            "EEA downloads API returned no pollutant measurements for pilot stations "
            f"{', '.join(station_ids)}. Check EEA_BASE_URL / dataset / lookback.",
        )

    grouped: dict[tuple[str, datetime], dict[str, float]] = defaultdict(dict)
    for item in measurements:
        key = (item.station_id, item.observed_at.replace(minute=0, second=0, microsecond=0))
        grouped[key][item.pollutant] = float(item.value)

    readings: list[EeaMeasurementReading] = []
    for (station_id, observed_at), pollutants in sorted(grouped.items(), key=lambda x: x[0][1]):
        station = station_by_id.get(station_id)
        if station is None:
            continue
        safe_id = station_id.lower().replace(" ", "-")
        stamp = observed_at.strftime("%Y%m%dT%H%M%SZ")
        readings.append(
            EeaMeasurementReading(
                local_id=f"eea-aq-{safe_id}-{stamp}",
                station_id=station_id,
                name=station.name,
                municipality=station.municipality,
                pilot_case=station.pilot_case,
                country_code=station.country_code,
                coordinates=station.coordinates,
                observed_at=observed_at,
                pm25=pollutants.get("pm25"),
                no2=pollutants.get("no2"),
                pm10=pollutants.get("pm10"),
                o3=pollutants.get("o3"),
                so2=pollutants.get("so2"),
            ),
        )
    if not readings:
        raise RuntimeError("EEA measurement grouping produced no AirQualityObserved rows")
    return readings


def extract_eea_measurements() -> EeaMeasurementReading:
    """Bonobo extract node: yield historized EEA AQ readings for pilot stations."""
    if not eea_is_configured():
        raise RuntimeError(
            "EEA client is not configured (set EEA_BASE_URL and EEA_STATIONS_QUERY_URL)",
        )
    stations = _fetch_live_stations()
    for reading in _group_measurements(stations):
        # Skip rows with no usable pollutants for the residual model.
        if reading.pm25 is None and reading.no2 is None:
            continue
        yield reading
