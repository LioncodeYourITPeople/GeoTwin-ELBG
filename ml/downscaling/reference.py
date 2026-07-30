"""EEA-style reference measurements for downscaling training and validation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import NamedTuple

import numpy as np
import pandas as pd

from sources.cams.pilot import PILOT_SITES


class _SyntheticStation(NamedTuple):
    """Offline-only station fixture — not used on the live path."""

    station_id: str
    local_id: str
    pilot_case: str
    municipality: str
    longitude: float
    latitude: float


# Opt-in CI fixtures only. Live training must load real EEA stations.
_SYNTHETIC_STATIONS: tuple[_SyntheticStation, ...] = (
    _SyntheticStation(
        station_id="GR-NESTOS-REF",
        local_id="eea-gr-nestos-ref",
        pilot_case="nestos",
        municipality="Nestos",
        longitude=24.704,
        latitude=41.196,
    ),
    _SyntheticStation(
        station_id="BG-SANDANSKI-REF",
        local_id="eea-bg-sandanski-ref",
        pilot_case="sandanski",
        municipality="Sandanski",
        longitude=23.271,
        latitude=41.567,
    ),
)


def cams_baseline_at_pilot(pilot_case: str, *, pollutant: str, hour_index: int) -> float:
    """Simple diurnal CAMS-like baseline at the pilot municipality centroid."""
    base = 18.0 if pollutant == "pm25" else 22.0
    site_boost = 2.0 if "nestos" in pilot_case else 3.5
    diurnal = 6.0 * np.sin((hour_index % 24) / 24.0 * 2 * np.pi)
    return float(base + site_boost + diurnal)


def require_live_eea_measurements() -> pd.DataFrame:
    """Live path: real EEA reference series are required (no synthetic inject)."""
    raise ValueError(
        "Live EEA reference measurements are required for downscaling. "
        "Ingest EEA stations via the EEA pipeline, or set "
        "use_synthetic_covariates=True for offline CI only.",
    )


def synthetic_eea_measurements(
    *,
    start: datetime | None = None,
    hours: int = 72,
    step_hours: int = 6,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate reference station time series for offline CI only.

    Residuals correlate with road density / elevation proxies so a residual
    downscaler can recover them without live EEA downloads. Do not use on the
    production path — call ``require_live_eea_measurements`` instead.
    """
    rng = np.random.default_rng(seed)
    origin = start or datetime(2026, 1, 1, tzinfo=UTC)
    rows: list[dict[str, object]] = []

    for step in range(0, hours, step_hours):
        observed_at = origin + timedelta(hours=step)
        for station in _SYNTHETIC_STATIONS:
            pilot = station.pilot_case
            lon, lat = station.longitude, station.latitude
            center = next(
                (s for s in PILOT_SITES if s.municipality.lower() == station.municipality.lower()),
                PILOT_SITES[0],
            )
            dist = np.hypot(lon - center.longitude, lat - center.latitude) * 111.0
            road_density = max(0.05, 1.4 * np.exp(-dist / 4.0))
            elevation = 50.0 + (lat - 41.0) * 400.0 + (lon - 24.0) * 80.0

            for pollutant in ("pm25", "no2"):
                cams = cams_baseline_at_pilot(pilot, pollutant=pollutant, hour_index=step)
                residual = 4.0 * road_density + 0.01 * elevation + float(rng.normal(0, 0.4))
                if pollutant == "no2":
                    residual *= 1.2
                value = max(1.0, cams + residual)
                rows.append(
                    {
                        "station_id": station.station_id,
                        "local_id": station.local_id,
                        "pilot_case": pilot,
                        "municipality": station.municipality,
                        "longitude": lon,
                        "latitude": lat,
                        "observed_at": observed_at,
                        "pollutant": pollutant,
                        "value": float(value),
                        "cams_baseline": float(cams),
                        "data_source": "EEA",
                    },
                )

    return pd.DataFrame(rows)
