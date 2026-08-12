from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from croniter import croniter


@dataclass(frozen=True, slots=True)
class IngestionJob:
    job_id: str
    graph: str
    schedule: str
    source: str
    description: str
    runner: str = "pipeline"
    args: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class GdprJob:
    job_id: str
    schedule: str
    description: str


GDPR_JOBS: tuple[GdprJob, ...] = (
    GdprJob(
        job_id="gdpr-retention",
        schedule="0 3 * * 0",
        description="Weekly GDPR retention: purge expired grants and enforce data retention policies",
    ),
)


# Ingestion job schedules (UTC). See cron/README.md.
INGESTION_JOBS: tuple[IngestionJob, ...] = (
    IngestionJob(
        job_id="cams",
        graph="cams_air_quality",
        schedule="0 */6 * * *",
        source="cams",
        description="CAMS air-quality forecast",
    ),
    IngestionJob(
        job_id="cams-weather",
        graph="cams_weather",
        schedule="0 */6 * * *",
        source="cams",
        description="CAMS meteorology forecast",
    ),
    IngestionJob(
        job_id="eea",
        graph="eea_stations",
        schedule="30 2 * * *",
        source="eea",
        description="EEA reference air-quality stations",
    ),
    IngestionJob(
        job_id="eea-measurements",
        graph="eea_measurements",
        schedule="45 2 * * *",
        source="eea",
        description="EEA pollutant measurement time series",
    ),
    IngestionJob(
        job_id="osm",
        graph="osm_roads",
        schedule="0 3 * * 0",
        source="osm",
        description="OSM road network summary",
    ),
    IngestionJob(
        job_id="eurostat",
        graph="eurostat_context",
        schedule="0 4 1 * *",
        source="eurostat",
        description="Eurostat demographic snapshot",
    ),
    IngestionJob(
        job_id="sentinel",
        graph="sentinel_catalog",
        schedule="15 */12 * * *",
        source="sentinel",
        description="Sentinel STAC catalog metadata",
    ),
    IngestionJob(
        job_id="sentinel-indicators",
        graph="sentinel_openeo",
        schedule="0 5 * * 1",
        source="openeo",
        description="Sentinel openEO environmental indicator composites",
    ),
    IngestionJob(
        job_id="dem",
        graph="dem_openeo",
        schedule="0 5 1 * *",
        source="openeo",
        description="Copernicus DEM GLO-30 via openEO",
    ),
    IngestionJob(
        job_id="reference-geodata",
        graph="reference_geodata",
        schedule="0 3 * * 0",
        source="osm",
        description="Reference vector layers for GeoServer (OSM, EEA, INSPIRE)",
    ),
    IngestionJob(
        job_id="scorpio-sync",
        graph="scorpio_to_postgis",
        schedule="30 2 * * *",
        source="scorpio",
        description="Sync Scorpio entity locations to PostGIS for WFS",
    ),
    IngestionJob(
        job_id="ml-dataset",
        graph="build-dataset",
        schedule="0 6 * * *",
        source="ml",
        description="Rebuild unified ML training dataset",
        runner="ml",
        args=("--strict", "--no-garage-limit"),
    ),
    IngestionJob(
        job_id="ml-train",
        graph="train-rf",
        schedule="30 6 * * 1",
        source="ml",
        description="Retrain Random Forest health risk classifier on latest dataset",
        runner="ml",
    ),
    IngestionJob(
        job_id="ml-forecast",
        graph="run-inference",
        schedule="30 6 * * *",
        source="ml",
        description="Run LSTM forecast + RF risk scoring, publish to Scorpio",
        runner="ml",
        args=("--mode", "full", "--publish"),
    ),
    IngestionJob(
        job_id="ml-score",
        graph="run-inference",
        schedule="0 7 * * 1",
        source="ml",
        description="Run RF risk scoring after weekly retrain, publish to Scorpio",
        runner="ml",
        args=("--mode", "rf", "--publish"),
    ),
    IngestionJob(
        job_id="municipal-reports",
        graph="generate-all",
        schedule="0 8 * * 1",
        source="reports",
        description="Weekly municipal analytics CSV reports",
        runner="report",
    ),
)


def validate_schedules() -> None:
    for job in INGESTION_JOBS:
        if not croniter.is_valid(job.schedule):
            raise ValueError(f"Invalid cron schedule for {job.job_id}: {job.schedule}")
    for job in GDPR_JOBS:
        if not croniter.is_valid(job.schedule):
            raise ValueError(f"Invalid cron schedule for {job.job_id}: {job.schedule}")


def next_run(
    schedule: str,
    *,
    after: datetime | None = None,
) -> datetime:
    base = after or datetime.now(UTC)
    return croniter(schedule, base).get_next(datetime)


def is_due(
    schedule: str,
    *,
    now: datetime,
    last_run: datetime | None,
) -> bool:
    if last_run is None:
        return False
    return next_run(schedule, after=last_run) <= now


def get_gdpr_job(job_id: str) -> GdprJob | None:
    for job in GDPR_JOBS:
        if job.job_id == job_id:
            return job
    return None


def get_job(job_id: str) -> IngestionJob | None:
    for job in INGESTION_JOBS:
        if job.job_id == job_id or job.graph == job_id:
            return job
    return None
