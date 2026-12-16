"""EEA-style reference measurements for downscaling training and validation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd

from ml.data.async_bridge import run_async
from ml.data.config import DatasetBuildConfig
from ml.data.schema import PRIMARY_POLLUTANT_COLUMNS
from ml.data.sources.air_quality import load_air_quality_async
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
    """Simple diurnal CAMS-like baseline at the pilot municipality centroid.

    Used only for synthetic / offline CI. Live training joins historized CAMS.
    """
    base = 18.0 if pollutant == "pm25" else 22.0
    site_boost = 2.0 if "nestos" in pilot_case else 3.5
    diurnal = 6.0 * np.sin((hour_index % 24) / 24.0 * 2 * np.pi)
    return float(base + site_boost + diurnal)


def _pilot_municipality(pilot_case: str) -> str:
    for site in PILOT_SITES:
        if site.municipality.lower() == pilot_case.lower() or pilot_case.lower() in site.site_id:
            return site.municipality
    return pilot_case.title()


def _long_format_eea_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Expand historized EEA AirQualityObserved rows to per-pollutant reference schema."""
    rows: list[dict[str, object]] = []
    for record in frame.to_dict(orient="records"):
        pilot = str(record.get("pilot_case") or "")
        observed_at = record.get("observed_at")
        lon = record.get("longitude")
        lat = record.get("latitude")
        municipality = record.get("municipality") or _pilot_municipality(pilot)
        entity_id = str(record.get("entity_id") or "")
        station_id = entity_id.rsplit(":", maxsplit=1)[-1]
        if station_id.startswith("eea-aq-"):
            # eea-aq-{station}-{stamp} → station token before last timestamp chunk
            parts = station_id.removeprefix("eea-aq-").rsplit("-", maxsplit=1)
            station_id = parts[0] if parts else station_id
        local_id = f"eea-{station_id}"
        for pollutant in PRIMARY_POLLUTANT_COLUMNS:
            value = record.get(pollutant)
            if value is None or (isinstance(value, float) and np.isnan(value)):
                continue
            rows.append(
                {
                    "station_id": station_id,
                    "local_id": local_id,
                    "pilot_case": pilot,
                    "municipality": municipality,
                    "longitude": float(lon) if lon is not None else None,
                    "latitude": float(lat) if lat is not None else None,
                    "observed_at": observed_at,
                    "pollutant": pollutant,
                    "value": float(value),
                    "data_source": "EEA",
                },
            )
    return pd.DataFrame(rows)


def require_live_eea_measurements(
    *,
    lookback_hours: int = 168,
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski"),
) -> pd.DataFrame:
    """Load historized EEA AirQualityObserved rows for pilot stations.

    Raises when no EEA series are available (no synthetic inject on live path).
    """
    end = datetime.now(UTC)
    start = end - timedelta(hours=max(1, lookback_hours))
    config = DatasetBuildConfig(
        start=start,
        end=end,
        output_dir=Path(".geotwin/data/processed/training"),
        pilot_cases=pilot_cases,
    )
    frame, warnings = run_async(load_air_quality_async(config))
    if frame.empty:
        detail = "; ".join(warnings) if warnings else "no rows"
        raise ValueError(
            "Live EEA reference measurements are required for downscaling. "
            f"No AirQualityObserved rows loaded ({detail}). "
            "Run the eea_measurements pipeline, or set "
            "use_synthetic_covariates=True for offline CI only.",
        )

    if "data_source" in frame.columns:
        eea = frame[frame["data_source"].astype(str).str.upper() == "EEA"].copy()
    else:
        eea = frame.copy()
    if eea.empty and "entity_id" in frame.columns:
        eea = frame[frame["entity_id"].astype(str).str.contains("eea-aq-", case=False, na=False)].copy()
    if eea.empty:
        raise ValueError(
            "Live EEA reference measurements are required for downscaling. "
            "Historized AirQualityObserved rows exist but none have dataSource=EEA. "
            "Run the eea_measurements pipeline, or set "
            "use_synthetic_covariates=True for offline CI only.",
        )

    long_frame = _long_format_eea_rows(eea)
    if long_frame.empty:
        raise ValueError(
            "Live EEA reference measurements are required for downscaling. "
            "EEA AirQualityObserved rows had no usable primary pollutant values.",
        )
    # Attach live CAMS baseline at station times (best-effort; missing → NaN for train filter).
    cams = frame[frame.get("data_source", pd.Series(dtype=str)).astype(str).str.upper() == "CAMS"]
    if cams.empty:
        cams = frame[~frame.index.isin(eea.index)]
    long_frame = attach_cams_baseline(long_frame, cams)
    return long_frame.reset_index(drop=True)


def attach_cams_baseline(reference: pd.DataFrame, cams: pd.DataFrame) -> pd.DataFrame:
    """Join nearest CAMS pilot observation as cams_baseline for each EEA row."""
    out = reference.copy()
    if "cams_baseline" not in out.columns:
        out["cams_baseline"] = np.nan
    if cams.empty or out.empty:
        return out

    cams = cams.copy()
    cams["observed_at"] = pd.to_datetime(cams["observed_at"], utc=True)
    out["observed_at"] = pd.to_datetime(out["observed_at"], utc=True)

    baselines: list[float] = []
    for row in out.itertuples(index=False):
        pilot = str(getattr(row, "pilot_case"))
        pollutant = str(getattr(row, "pollutant"))
        observed_at = getattr(row, "observed_at")
        subset = cams[cams["pilot_case"] == pilot]
        if subset.empty or pollutant not in subset.columns:
            baselines.append(float("nan"))
            continue
        deltas = (subset["observed_at"] - observed_at).abs()
        idx = deltas.idxmin()
        value = subset.loc[idx, pollutant]
        try:
            baselines.append(float(value) if value is not None and not pd.isna(value) else float("nan"))
        except (TypeError, ValueError):
            baselines.append(float("nan"))
    out["cams_baseline"] = baselines
    return out


def load_cams_baseline_lookup(
    *,
    start: datetime,
    end: datetime,
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski"),
) -> pd.DataFrame:
    """Load historized CAMS AirQualityObserved for live apply baselines."""
    config = DatasetBuildConfig(start=start, end=end, output_dir=Path(".geotwin/data/processed/training"), pilot_cases=pilot_cases)
    frame, _warnings = run_async(load_air_quality_async(config))
    if frame.empty:
        return frame
    if "data_source" in frame.columns:
        cams = frame[frame["data_source"].astype(str).str.upper() == "CAMS"].copy()
        if not cams.empty:
            return cams
    return frame


def cams_baseline_from_frame(
    cams: pd.DataFrame,
    *,
    pilot_case: str,
    pollutant: str,
    observed_at: datetime,
    fallback: float | None = None,
) -> float:
    """Nearest CAMS value for pilot/pollutant/time, or fallback / diurnal formula."""
    if cams is not None and not cams.empty and pollutant in cams.columns:
        subset = cams[cams["pilot_case"] == pilot_case]
        if not subset.empty:
            times = pd.to_datetime(subset["observed_at"], utc=True)
            target = pd.Timestamp(observed_at)
            if target.tzinfo is None:
                target = target.tz_localize("UTC")
            idx = (times - target).abs().idxmin()
            value = subset.loc[idx, pollutant]
            if value is not None and not pd.isna(value):
                return float(value)
    if fallback is not None:
        return float(fallback)
    hour_index = int(getattr(observed_at, "hour", 12))
    return cams_baseline_at_pilot(pilot_case, pollutant=pollutant, hour_index=hour_index)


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

            for pollutant in PRIMARY_POLLUTANT_COLUMNS:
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
