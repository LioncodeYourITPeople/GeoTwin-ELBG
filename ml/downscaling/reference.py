"""Synthetic EEA-style reference measurements for training and validation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd

from pipelines.nodes.extract_eea import mock_eea_stations
from sources.cams.pilot import PILOT_SITES


def cams_baseline_at_pilot(pilot_case: str, *, pollutant: str, hour_index: int) -> float:
    """Simple diurnal CAMS-like baseline at the pilot municipality centroid."""
    base = 18.0 if pollutant == "pm25" else 22.0
    site_boost = 2.0 if "nestos" in pilot_case else 3.5
    diurnal = 6.0 * np.sin((hour_index % 24) / 24.0 * 2 * np.pi)
    return float(base + site_boost + diurnal)


def synthetic_eea_measurements(
    *,
    start: datetime | None = None,
    hours: int = 72,
    step_hours: int = 6,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate reference station time series with neighbourhood residual structure.

    Residuals correlate with road density / elevation proxies so a residual
    downscaler can recover them in CI without live EEA downloads.
    """
    rng = np.random.default_rng(seed)
    origin = start or datetime(2026, 1, 1, tzinfo=UTC)
    stations = mock_eea_stations()
    rows: list[dict[str, object]] = []

    for step in range(0, hours, step_hours):
        observed_at = origin + timedelta(hours=step)
        for station in stations:
            pilot = station.pilot_case.value
            lon, lat = station.coordinates
            # Match synthetic covariate formulas near the station.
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
