"""Chart-ready aggregates for municipal analytics dashboards."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from auth.pilot_scope import (
    DashboardProfile,
    allowed_pilot_cases,
    dashboard_profile,
    extract_pilot_case,
    municipality_label,
    show_platform_operations,
)
from broker.context import GEOTWIN_ENTITY_TYPES, GEOTWIN_SUPPORTED_MODELS
from broker.exceptions import BrokerError
from broker.historization import (
    air_quality_kpis_by_pilot,
    count_observations_by_day,
    count_observations_by_day_and_pilot,
    count_observations_by_entity_type,
)
from broker.ngsi_attrs import infer_pilot_case
from broker.schemas import EntityQuery
from broker.service import broker_is_configured, query_entities
from broker.context import ENTITY_TYPE_POINT_OF_INTEREST
from broker.ngsi_attrs import infer_pilot_case, ngsi_property_value
from catalog.dcat import AccessLevel, list_datasets
from cron.schedules import INGESTION_JOBS
from db.geospatial_publication import scorpio_summary_by_pilot_region
from db.raster_layers import (
    count_raster_layers,
    count_raster_layers_by_indicator,
    count_raster_layers_by_pilot_region,
)
from geotwin_paths import lstm_model_dir, random_forest_model_dir, training_dataset_dir
from pipelines.run import list_graph_names
from sources.pilot_regions import PILOT_REGIONS

from app.platform_overview import _artifact_ready, _lstm_ready

ANALYTICS_WINDOW_DAYS = frozenset({7, 14, 30, 90})
DEFAULT_ANALYTICS_WINDOW_DAYS = 30


def resolve_analytics_window_days(days: int) -> int:
    """Return a supported analytics window or raise ValueError."""
    if days not in ANALYTICS_WINDOW_DAYS:
        allowed = ", ".join(str(value) for value in sorted(ANALYTICS_WINDOW_DAYS))
        raise ValueError(f"days must be one of: {allowed}")
    return days


class ChartDataPoint(BaseModel):
    name: str
    value: float | int
    category: str | None = None
    metric: str | None = None


class RegionalTrendPoint(BaseModel):
    name: str
    region: str
    value: float | int
    category: str | None = None
    metric: str | None = None


class RegionalComparisonRow(BaseModel):
    municipality: str
    pilot_case: str
    pm25_avg: float | None = None
    no2_avg: float | None = None
    pm10_avg: float | None = None
    o3_avg: float | None = None
    observations: int = 0
    raster_layers: int = 0
    live_entities: int = 0
    vulnerability_avg: float | None = None


class AnalyticsSummary(BaseModel):
    total_layers: int
    total_historized_observations: int
    open_datasets: int
    live_entities: int
    ingestion_jobs: int
    pipeline_graphs: int
    ml_artifacts_ready: int
    ml_artifacts_total: int


class PlatformAnalyticsResponse(BaseModel):
    profile: str
    allowed_pilot_cases: list[str]
    primary_pilot_case: str | None = None
    window_days: int = DEFAULT_ANALYTICS_WINDOW_DAYS
    summary: AnalyticsSummary
    layers_by_indicator: list[ChartDataPoint]
    historized_by_entity_type: list[ChartDataPoint]
    live_by_entity_type: list[ChartDataPoint]
    observations_by_day: list[ChartDataPoint]
    ml_artifacts: list[ChartDataPoint]
    data_models: list[ChartDataPoint]
    ingestion_schedules: list[ChartDataPoint]
    regional_observation_trends: list[RegionalTrendPoint]
    regional_comparison: list[RegionalComparisonRow]
    layers_by_pilot_region: list[ChartDataPoint]
    pollutant_kpis: list[ChartDataPoint]
    show_platform_operations: bool = False


def _observations_timeline(
    counts_by_day: dict[str, int],
    *,
    days: int = DEFAULT_ANALYTICS_WINDOW_DAYS,
) -> list[ChartDataPoint]:
    today = datetime.now(UTC).date()
    points: list[ChartDataPoint] = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        key = day.strftime("%Y-%m-%d")
        label = day.strftime("%b %d")
        points.append(
            ChartDataPoint(name=label, value=counts_by_day.get(key, 0), category=key),
        )
    return points


def _regional_observation_trends(
    counts_by_pilot: dict[str, dict[str, int]],
    *,
    days: int = DEFAULT_ANALYTICS_WINDOW_DAYS,
) -> list[RegionalTrendPoint]:
    today = datetime.now(UTC).date()
    points: list[RegionalTrendPoint] = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        key = day.strftime("%Y-%m-%d")
        label = day.strftime("%b %d")
        for pilot_case, day_counts in counts_by_pilot.items():
            points.append(
                RegionalTrendPoint(
                    name=label,
                    region=municipality_label(pilot_case),
                    value=day_counts.get(key, 0),
                    category=pilot_case,
                    metric="observations",
                ),
            )
    return points


def _pollutant_kpi_points(
    kpis: dict[str, dict[str, float | int | None]],
) -> list[ChartDataPoint]:
    points: list[ChartDataPoint] = []
    for pilot_case, metrics in kpis.items():
        municipality = municipality_label(pilot_case)
        for metric_key, label in (
            ("pm25_avg", "PM2.5 avg"),
            ("no2_avg", "NO₂ avg"),
            ("pm10_avg", "PM10 avg"),
            ("o3_avg", "O₃ avg"),
        ):
            value = metrics.get(metric_key)
            if value is not None:
                points.append(
                    ChartDataPoint(
                        name=municipality,
                        value=round(float(value), 2),
                        category=label,
                    ),
                )
    return points


async def _vulnerability_avg_by_pilot() -> dict[str, float]:
    averages: dict[str, list[float]] = {
        region.region_id: [] for region in PILOT_REGIONS
    }
    if not broker_is_configured():
        return {}

    try:
        entities = await query_entities(
            EntityQuery(type=ENTITY_TYPE_POINT_OF_INTEREST, limit=1000),
        )
    except BrokerError:
        return {}

    for entity in entities:
        raw_score = ngsi_property_value(
            entity,
            "vulnerabilityScore",
            entity_type=ENTITY_TYPE_POINT_OF_INTEREST,
        )
        if raw_score is None:
            continue
        try:
            score = float(raw_score)
        except (TypeError, ValueError):
            continue
        pilot_case = infer_pilot_case(entity)
        if pilot_case in averages:
            averages[pilot_case].append(score)

    return {
        pilot_case: sum(values) / len(values)
        for pilot_case, values in averages.items()
        if values
    }


async def _live_entity_counts_by_pilot() -> dict[str, int]:
    counts: dict[str, int] = {region.region_id: 0 for region in PILOT_REGIONS}
    if not broker_is_configured():
        return counts

    for entity_type in GEOTWIN_ENTITY_TYPES:
        try:
            entities = await query_entities(EntityQuery(type=entity_type, limit=1000))
        except BrokerError:
            continue
        for entity in entities:
            pilot_value = infer_pilot_case(entity)
            if pilot_value in counts:
                counts[pilot_value] += 1
    return counts


async def _live_entity_counts() -> dict[str, int]:
    counts: dict[str, int] = {}
    if not broker_is_configured():
        return counts

    for entity_type in GEOTWIN_ENTITY_TYPES:
        try:
            entities = await query_entities(
                EntityQuery(type=entity_type, limit=1000),
            )
            counts[entity_type] = len(entities)
        except BrokerError:
            counts[entity_type] = 0
    return counts


def _ml_artifact_points() -> list[ChartDataPoint]:
    artifacts = [
        ("Training dataset", _artifact_ready(training_dataset_dir() / "dataset_manifest.json")),
        ("LSTM forecaster", _lstm_ready()),
        (
            "Random Forest classifier",
            _artifact_ready(random_forest_model_dir() / "metrics.json"),
        ),
    ]
    return [
        ChartDataPoint(name=name, value=1 if ready else 0)
        for name, ready in artifacts
    ]


def _build_regional_comparison(
    *,
    pilot_cases: tuple[str, ...],
    aq_kpis: dict[str, dict[str, float | int | None]],
    layers_by_region: dict[str, int],
    live_by_pilot: dict[str, int],
    vulnerability_by_pilot: dict[str, float],
    scorpio_summary: dict[str, dict[str, float | int | None]],
) -> list[RegionalComparisonRow]:
    rows: list[RegionalComparisonRow] = []
    for pilot_case in pilot_cases:
        metrics = aq_kpis.get(pilot_case, {})
        scorpio = scorpio_summary.get(pilot_case, {})
        vulnerability_avg = vulnerability_by_pilot.get(pilot_case)
        if vulnerability_avg is None:
            raw = scorpio.get("vulnerability_avg")
            vulnerability_avg = float(raw) if raw is not None else None
        rows.append(
            RegionalComparisonRow(
                municipality=municipality_label(pilot_case),
                pilot_case=pilot_case,
                pm25_avg=metrics.get("pm25_avg"),  # type: ignore[arg-type]
                no2_avg=metrics.get("no2_avg"),  # type: ignore[arg-type]
                pm10_avg=metrics.get("pm10_avg"),  # type: ignore[arg-type]
                o3_avg=metrics.get("o3_avg"),  # type: ignore[arg-type]
                observations=int(metrics.get("observations") or 0),
                raster_layers=layers_by_region.get(pilot_case, 0),
                live_entities=live_by_pilot.get(pilot_case, 0),
                vulnerability_avg=vulnerability_avg,
            ),
        )
    return rows


async def build_platform_analytics(
    session: AsyncSession,
    user: User,
    *,
    days: int = DEFAULT_ANALYTICS_WINDOW_DAYS,
) -> PlatformAnalyticsResponse:
    window_days = resolve_analytics_window_days(days)
    profile = dashboard_profile(user)
    pilot_cases = allowed_pilot_cases(user)
    primary_pilot = extract_pilot_case(user) if profile == DashboardProfile.MUNICIPAL else None
    include_platform = show_platform_operations(user)

    indicator_region = pilot_cases[0] if len(pilot_cases) == 1 else None
    by_indicator = await count_raster_layers_by_indicator(
        session,
        pilot_region=indicator_region,
    )
    layers_by_region = await count_raster_layers_by_pilot_region(session)
    filtered_layers_by_region = {
        region: count
        for region, count in layers_by_region.items()
        if region in pilot_cases
    }
    total_layers = sum(filtered_layers_by_region.values())

    historized = await count_observations_by_entity_type(session)
    observations_by_day = await count_observations_by_day(
        session,
        days=window_days,
        pilot_cases=pilot_cases if not include_platform else None,
    )
    regional_day_counts = await count_observations_by_day_and_pilot(
        session,
        days=window_days,
        pilot_cases=pilot_cases,
    )
    aq_kpis = await air_quality_kpis_by_pilot(
        session,
        pilot_cases=pilot_cases,
        days=window_days,
    )
    scorpio_summary = await scorpio_summary_by_pilot_region(session, pilot_regions=pilot_cases)
    live_by_pilot = await _live_entity_counts_by_pilot()
    live_counts = await _live_entity_counts()
    vulnerability_by_pilot = await _vulnerability_avg_by_pilot()

    open_datasets = [
        dataset
        for dataset in list_datasets()
        if dataset.access_level == AccessLevel.OPEN
    ]
    ml_artifacts = _ml_artifact_points() if include_platform else []
    ml_ready = sum(point.value for point in ml_artifacts)

    filtered_live_by_pilot = {
        pilot: live_by_pilot.get(pilot, 0) for pilot in pilot_cases
    }

    return PlatformAnalyticsResponse(
        profile=profile.value,
        allowed_pilot_cases=list(pilot_cases),
        primary_pilot_case=primary_pilot,
        window_days=window_days,
        summary=AnalyticsSummary(
            total_layers=total_layers,
            total_historized_observations=sum(
                int(row.observations) for row in _build_regional_comparison(
                    pilot_cases=pilot_cases,
                    aq_kpis=aq_kpis,
                    layers_by_region=filtered_layers_by_region,
                    live_by_pilot=filtered_live_by_pilot,
                    vulnerability_by_pilot=vulnerability_by_pilot,
                    scorpio_summary=scorpio_summary,
                )
            ),
            open_datasets=len(open_datasets) if include_platform else 0,
            live_entities=sum(filtered_live_by_pilot.values()),
            ingestion_jobs=len(INGESTION_JOBS) if include_platform else 0,
            pipeline_graphs=max(len(list_graph_names()) - 1, 0) if include_platform else 0,
            ml_artifacts_ready=int(ml_ready),
            ml_artifacts_total=len(ml_artifacts),
        ),
        layers_by_indicator=[
            ChartDataPoint(name=indicator, value=count)
            for indicator, count in by_indicator.items()
        ],
        historized_by_entity_type=[
            ChartDataPoint(name=entity_type, value=historized.get(entity_type, 0))
            for entity_type in GEOTWIN_ENTITY_TYPES
        ],
        live_by_entity_type=[
            ChartDataPoint(name=entity_type, value=live_counts.get(entity_type, 0))
            for entity_type in GEOTWIN_ENTITY_TYPES
        ],
        observations_by_day=_observations_timeline(
            observations_by_day,
            days=window_days,
        ),
        ml_artifacts=ml_artifacts,
        data_models=[
            ChartDataPoint(
                name=str(model["type"]),
                value=1 if model.get("status", "core") == "core" else 0,
            )
            for model in GEOTWIN_SUPPORTED_MODELS
        ] if include_platform else [],
        ingestion_schedules=[
            ChartDataPoint(
                name=job.description,
                value=1,
                category=job.schedule,
                metric=job.source,
            )
            for job in INGESTION_JOBS
        ] if include_platform else [],
        regional_observation_trends=_regional_observation_trends(
            regional_day_counts,
            days=window_days,
        ),
        regional_comparison=_build_regional_comparison(
            pilot_cases=pilot_cases,
            aq_kpis=aq_kpis,
            layers_by_region=filtered_layers_by_region,
            live_by_pilot=filtered_live_by_pilot,
            vulnerability_by_pilot=vulnerability_by_pilot,
            scorpio_summary=scorpio_summary,
        ),
        layers_by_pilot_region=[
            ChartDataPoint(
                name=municipality_label(region),
                value=count,
                category=region,
            )
            for region, count in filtered_layers_by_region.items()
        ],
        pollutant_kpis=_pollutant_kpi_points(aq_kpis),
        show_platform_operations=include_platform,
    )
