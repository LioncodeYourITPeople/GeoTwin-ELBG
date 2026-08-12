"""Synthetic training data for local ML development without live ingestion."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from broker.extensions import CountryCode, DataSource, PilotCase
from broker.historization import record_entity_observation
from broker.smart_models import build_air_quality_observed
from ml.data.align import align_sources
from ml.data.async_bridge import run_with_db
from ml.data.clean import clean_frame
from ml.data.config import BuildResult, DatasetBuildConfig, QualityGates
from ml.data.export import export_dataset
from ml.data.features import engineer_features
from ml.data.labels import snapshot_label_columns
from ml.data.load_sources import SourceFrames
from ml.data.quality import validate_quality
from ml.data.schema import SATELLITE_INDICATORS
from ml.data.split import split_and_scale
from sources.pilot_regions import PILOT_REGIONS

logger = logging.getLogger(__name__)

DEFAULT_DUMMY_HISTORY_DAYS = 120
DEFAULT_FREQ_HOURS = 6

_PILOT_PROFILES: dict[str, dict[str, float | str]] = {
    "nestos": {
        "municipality": "Nestos",
        "country_code": "GR",
        "longitude": 24.692,
        "latitude": 41.129,
        "pm25_base": 18.0,
        "no2_base": 22.0,
        "pm10_base": 28.0,
        "o3_base": 45.0,
        "so2_base": 5.0,
        "temperature_base": 18.0,
        "elderly_share": 0.22,
        "children_share": 0.16,
        "road_count": 120.0,
    },
    "sandanski": {
        "municipality": "Sandanski",
        "country_code": "BG",
        "longitude": 23.271,
        "latitude": 41.567,
        "pm25_base": 22.0,
        "no2_base": 28.0,
        "pm10_base": 32.0,
        "o3_base": 50.0,
        "so2_base": 6.0,
        "temperature_base": 20.0,
        "elderly_share": 0.24,
        "children_share": 0.17,
        "road_count": 95.0,
    },
}


@dataclass(frozen=True, slots=True)
class DummyDatasetConfig:
    """Parameters for generating a synthetic training dataset."""

    output_dir: Path
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski")
    history_days: int = DEFAULT_DUMMY_HISTORY_DAYS
    freq: str = "6h"
    seed: int = 42
    min_history_steps: int = 3
    quality_gates: QualityGates | None = None

    def to_build_config(self, *, end: datetime | None = None) -> DatasetBuildConfig:
        end_ts = end or datetime.now(UTC)
        start_ts = end_ts - timedelta(days=self.history_days)
        return DatasetBuildConfig(
            start=start_ts,
            end=end_ts,
            output_dir=self.output_dir,
            pilot_cases=self.pilot_cases,
            freq=self.freq,
            min_history_steps=self.min_history_steps,
            quality_gates=self.quality_gates or QualityGates(),
        )


def _freq_hours(freq: str) -> int:
    if str(freq).endswith("h"):
        return max(1, int(str(freq).rstrip("h")))
    return 1


def _time_index(
    *,
    start: datetime,
    end: datetime,
    freq_hours: int,
) -> list[datetime]:
    timestamps: list[datetime] = []
    current = start
    step = timedelta(hours=freq_hours)
    while current <= end:
        timestamps.append(current)
        current += step
    return timestamps


def generate_pollution_frame(config: DatasetBuildConfig, *, seed: int = 42) -> pd.DataFrame:
    """Generate synthetic air-quality observations per pilot case."""
    rng = np.random.default_rng(seed)
    freq_hours = _freq_hours(config.freq)
    timestamps = _time_index(
        start=config.start,
        end=config.end,
        freq_hours=freq_hours,
    )
    rows: list[dict[str, object]] = []

    for pilot_case in config.pilot_cases:
        profile = _PILOT_PROFILES.get(pilot_case)
        if profile is None:
            logger.warning("Unknown pilot_case %s — skipping", pilot_case)
            continue

        for idx, observed_at in enumerate(timestamps):
            seasonal = np.sin(2 * np.pi * idx / (24 / freq_hours * 30))
            weekly = np.sin(2 * np.pi * idx / (24 / freq_hours * 7))
            noise = rng.normal(0.0, 1.5)

            pm25 = float(profile["pm25_base"]) + 4.0 * seasonal + 2.0 * weekly + noise
            no2 = float(profile["no2_base"]) + 3.0 * seasonal + 1.5 * weekly + noise * 0.8
            if idx % 37 == 0:
                pm25 += 20.0
                no2 += 15.0

            rows.append(
                {
                    "observed_at": observed_at,
                    "pilot_case": pilot_case,
                    "longitude": float(profile["longitude"]),
                    "latitude": float(profile["latitude"]),
                    "municipality": str(profile["municipality"]),
                    "country_code": str(profile["country_code"]),
                    "pm25": max(1.0, pm25),
                    "no2": max(1.0, no2),
                    "pm10": max(1.0, float(profile["pm10_base"]) + pm25 * 0.6),
                    "o3": max(1.0, float(profile["o3_base"]) + seasonal * 5.0),
                    "so2": max(0.1, float(profile["so2_base"]) + noise * 0.2),
                    "air_quality_index": int(min(500, max(0, round(pm25 * 2.5)))),
                },
            )

    frame = pd.DataFrame(rows)
    if not frame.empty:
        frame["observed_at"] = pd.to_datetime(frame["observed_at"], utc=True)
        frame = frame.sort_values(["pilot_case", "observed_at"]).reset_index(drop=True)
    return frame


def generate_weather_frame(
    pollution: pd.DataFrame,
    config: DatasetBuildConfig,
    *,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate meteorology aligned to pollution timestamps."""
    if pollution.empty:
        return pd.DataFrame()

    rng = np.random.default_rng(seed + 1)
    rows: list[dict[str, object]] = []
    for row in pollution.itertuples(index=False):
        profile = _PILOT_PROFILES.get(str(row.pilot_case), {})
        base_temp = float(profile.get("temperature_base", 18.0))
        hour = pd.Timestamp(row.observed_at).hour
        diurnal = np.sin(2 * np.pi * (hour - 6) / 24.0)
        rows.append(
            {
                "observed_at": row.observed_at,
                "pilot_case": row.pilot_case,
                "temperature": base_temp + 6.0 * diurnal + rng.normal(0.0, 0.5),
                "relative_humidity": 50.0 + 15.0 * np.cos(2 * np.pi * hour / 24.0) + rng.normal(0, 2),
                "wind_speed": 2.5 + rng.normal(0.0, 0.4),
            },
        )

    weather = pd.DataFrame(rows)
    weather["relative_humidity"] = weather["relative_humidity"].clip(20.0, 95.0)
    weather["wind_speed"] = weather["wind_speed"].clip(0.1, 15.0)
    return weather


def generate_satellite_frame(
    pollution: pd.DataFrame,
    *,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate sparse satellite indicator composites."""
    if pollution.empty:
        return pd.DataFrame()

    rng = np.random.default_rng(seed + 2)
    rows: list[dict[str, object]] = []
    for pilot_case, group in pollution.groupby("pilot_case", sort=False):
        daily = (
            group.set_index("observed_at")
            .resample("1D")
            .first()
            .dropna(subset=["pilot_case"])
            .reset_index()
        )
        for offset, row in enumerate(daily.itertuples(index=False)):
            entry: dict[str, object] = {
                "observed_at": row.observed_at,
                "pilot_case": pilot_case,
            }
            for indicator in SATELLITE_INDICATORS:
                base = {"ndvi": 0.4, "no2": 0.00012, "aerosol": 0.08, "lst": 295.0}[indicator]
                entry[f"sat_{indicator}_mean"] = base + rng.normal(0.0, 0.02) + offset * 0.001
                entry[f"sat_{indicator}_std"] = abs(rng.normal(0.03, 0.01))
            rows.append(entry)

    return pd.DataFrame(rows)


def generate_osm_frame(pilot_cases: tuple[str, ...]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for pilot_case in pilot_cases:
        profile = _PILOT_PROFILES.get(pilot_case, {})
        rows.append(
            {
                "pilot_case": pilot_case,
                "osm_road_count": float(profile.get("road_count", 100.0)),
                "osm_hwy_primary": float(profile.get("road_count", 100.0)) * 0.05,
                "osm_hwy_residential": float(profile.get("road_count", 100.0)) * 0.6,
            },
        )
    return pd.DataFrame(rows)


def generate_eurostat_frame(pilot_cases: tuple[str, ...]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for pilot_case in pilot_cases:
        profile = _PILOT_PROFILES.get(pilot_case, {})
        rows.append(
            {
                "pilot_case": pilot_case,
                "eurostat_elderly_share": float(profile.get("elderly_share", 0.2)),
                "eurostat_children_share": float(profile.get("children_share", 0.18)),
                "eurostat_0": 1000.0,
                "eurostat_1": 800.0,
            },
        )
    return pd.DataFrame(rows)


def build_synthetic_source_frames(
    config: DatasetBuildConfig,
    *,
    seed: int = 42,
) -> SourceFrames:
    """Assemble all synthetic source tables for the dataset builder."""
    pollution = generate_pollution_frame(config, seed=seed)
    weather = generate_weather_frame(pollution, config, seed=seed)
    satellite = generate_satellite_frame(pollution, seed=seed)
    osm = generate_osm_frame(config.pilot_cases)
    eurostat = generate_eurostat_frame(config.pilot_cases)

    return SourceFrames(
        pollution=pollution,
        weather=weather,
        satellite=satellite,
        osm=osm,
        eurostat=eurostat,
        warnings=("Synthetic dummy data — not suitable for production models",),
        source_row_counts={
            "air_quality": len(pollution),
            "meteorology": len(weather),
            "satellite": len(satellite),
            "osm": len(osm),
            "eurostat": len(eurostat),
        },
    )


def pollution_row_to_entity(row: pd.Series) -> dict:
    """Convert a pollution dataframe row to an NGSI-LD AirQualityObserved entity."""
    pilot_case = str(row["pilot_case"])
    local_id = f"{pilot_case}-aq-dummy"
    return build_air_quality_observed(
        local_id,
        municipality=str(row["municipality"]),
        pilot_case=PilotCase(pilot_case),
        country_code=CountryCode(str(row["country_code"])),
        data_source=DataSource.FORECAST,
        coordinates=(float(row["longitude"]), float(row["latitude"])),
        pm25=float(row["pm25"]),
        pm10=float(row["pm10"]) if pd.notna(row.get("pm10")) else None,
        no2=float(row["no2"]) if pd.notna(row.get("no2")) else None,
        o3=float(row["o3"]) if pd.notna(row.get("o3")) else None,
        so2=float(row["so2"]) if pd.notna(row.get("so2")) else None,
        air_quality_index=int(row["air_quality_index"]),
        is_forecast=False,
        date_observed=row["observed_at"].to_pydatetime()
        if hasattr(row["observed_at"], "to_pydatetime")
        else row["observed_at"],
    )


def seed_pollution_history(
    pollution: pd.DataFrame,
    *,
    source: str = "dummy_seed",
) -> int:
    """Persist synthetic pollution rows to TimescaleDB ngsi_observation_history."""
    if pollution.empty:
        return 0

    async def _persist(session) -> None:
        for _, row in pollution.iterrows():
            entity = pollution_row_to_entity(row)
            await record_entity_observation(session, entity, source=source)

    run_with_db(_persist)
    return len(pollution)


def build_dummy_dataset(
    config: DummyDatasetConfig,
    *,
    seed_db: bool = False,
) -> BuildResult:
    """Generate synthetic sources and export a full training dataset."""
    build_config = config.to_build_config()
    sources = build_synthetic_source_frames(build_config, seed=config.seed)

    if sources.pollution.empty:
        raise ValueError("Synthetic pollution frame is empty")

    aligned = align_sources(
        sources.pollution,
        sources.weather,
        sources.satellite,
        sources.osm,
        sources.eurostat,
        build_config,
    )
    if aligned.empty:
        raise ValueError("Synthetic alignment produced an empty dataset")

    cleaned, clean_report = clean_frame(aligned, build_config)
    featured = engineer_features(cleaned, build_config)
    if featured.empty:
        raise ValueError("Feature engineering removed all synthetic rows")

    featured = snapshot_label_columns(featured)
    splits = split_and_scale(featured, build_config)
    warnings = list(sources.warnings)
    warnings.extend(validate_quality(featured, splits, build_config))

    manifest_path = export_dataset(
        splits,
        build_config,
        warnings=warnings,
        clean_report=clean_report,
        source_row_counts=sources.source_row_counts,
    )

    if seed_db:
        try:
            seeded = seed_pollution_history(sources.pollution, source="dummy_seed")
            logger.info("Seeded %d air-quality observations to TimescaleDB", seeded)
        except Exception as exc:
            warnings.append(f"TimescaleDB seed failed: {exc}")
            logger.warning("Could not seed TimescaleDB: %s", exc)

    logger.info(
        "Dummy dataset exported to %s (train=%d, val=%d, test=%d)",
        build_config.output_dir,
        len(splits.train),
        len(splits.val),
        len(splits.test),
    )

    return BuildResult(
        train_rows=len(splits.train),
        val_rows=len(splits.val),
        test_rows=len(splits.test),
        output_dir=build_config.output_dir,
        manifest_path=manifest_path,
        warnings=warnings,
    )


def pilot_region_ids() -> tuple[str, ...]:
    return tuple(region.region_id for region in PILOT_REGIONS)
