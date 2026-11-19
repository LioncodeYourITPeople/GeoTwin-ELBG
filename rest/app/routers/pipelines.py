"""Bonobo ingestion pipeline routes."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from pipelines.backfill.config import BackfillConfig, BackfillSource
from pipelines.backfill.coverage import align_observed_slots, build_slot_coverage
from pipelines.backfill.orchestrator import BackfillResult, run_backfill
from pipelines.run import list_graph_names, run_graph

from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAdmin
from app.pipelines_backfill import BackfillResponse, backfill_response, parse_backfill_datetime
from app.schemas.jobs import JobEnqueueResponse

router = APIRouter(prefix="/pipelines", tags=["pipelines"])

_CAMS_COVERAGE_ENTITY_TYPES = frozenset({"AirQualityObserved", "WeatherObserved"})
_MAX_COVERAGE_RANGE_DAYS = 750


class PipelineGraphInfo(BaseModel):
    name: str
    description: str | None = None


class PipelineListResponse(BaseModel):
    graphs: list[PipelineGraphInfo]


class PipelineRunResponse(BaseModel):
    graph: str
    status: str = "completed"


class BackfillRequest(BaseModel):
    until: datetime | None = Field(
        default=None,
        description="Earliest timestamp to backfill (default: 1 year ago)",
    )
    end: datetime | None = Field(
        default=None,
        description="Latest timestamp to backfill (default: now)",
    )
    sources: list[BackfillSource] = Field(
        default_factory=lambda: ["all"],
        description=(
            "Sources to backfill: cams, cams-weather, static, sentinel, or all"
        ),
    )
    resume: bool = True
    build_dataset: bool = False
    dataset_output: str | None = None


class CoverageGapItem(BaseModel):
    start: datetime
    end: datetime
    missing_slots: int
    suggested_sources: list[BackfillSource] = Field(default_factory=list)


class CoverageTimelinePoint(BaseModel):
    at: datetime
    status: Literal["covered", "missing"]


class IngestionCoverageResponse(BaseModel):
    entity_type: str
    since: datetime
    until: datetime
    step_hours: int
    pilot_cases: list[str] | None = None
    expected_slots: int
    covered_slots: int
    missing_slots: int
    coverage_pct: float
    gaps: list[CoverageGapItem]
    timeline: list[CoverageTimelinePoint] = Field(default_factory=list)


_GRAPH_DESCRIPTIONS: dict[str, str] = {
    "all": "Run every ingestion graph sequentially",
    "cams_air_quality": "CAMS ADS forecast to AirQualityObserved",
    "cams_weather": "CAMS ADS meteorology to WeatherObserved",
    "cams_demo": "Combined CAMS air-quality then weather (manual convenience)",
    "eea_stations": "EEA reference stations to PointOfInterest",
    "eea_measurements": "EEA pollutant measurements linked to stations",
    "vulnerable_facilities": "Vulnerable facilities (schools, hospitals) for exposure",
    "osm_roads": "OSM road network summary sidecar",
    "dem_openeo": "Copernicus DEM elevation via openEO",
    "eurostat_context": "Eurostat demographic snapshot sidecar",
    "sentinel_catalog": "Sentinel STAC metadata sidecar",
    "sentinel_openeo": "Sentinel openEO NDVI/NO2/aerosol/LST composites",
    "reference_geodata": "Reference vector layers (OSM, EEA, INSPIRE) to PostGIS",
    "scorpio_to_postgis": "Sync Scorpio entity locations to PostGIS for WFS",
}


def _sources_for_entity_type(entity_type: str) -> list[BackfillSource]:
    if entity_type == "AirQualityObserved":
        return ["cams"]
    if entity_type == "WeatherObserved":
        return ["cams-weather"]
    return []


def _parse_coverage_datetime(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid datetime: {value}",
        ) from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


@router.get("/coverage", response_model=IngestionCoverageResponse)
async def read_ingestion_coverage(
    _user: Annotated[User, Depends(RequireAdmin)],
    session: AsyncSession = Depends(get_async_session),
    entity_type: str = Query(
        "AirQualityObserved",
        description="Historized NGSI-LD type to compare against CAMS slot schedule",
    ),
    since: str | None = Query(
        None,
        description="Range start (ISO-8601 UTC). Default: 30 days before ``until``.",
    ),
    until: str | None = Query(
        None,
        description="Range end (ISO-8601 UTC). Default: now.",
    ),
    pilot_case: str | None = Query(
        None,
        description="Optional pilot case filter (e.g. nestos). Omit for all pilots.",
    ),
    step_hours: int = Query(12, ge=1, le=24),
    include_timeline: bool = Query(True),
) -> IngestionCoverageResponse:
    if entity_type not in _CAMS_COVERAGE_ENTITY_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported entity_type '{entity_type}'. "
                f"Use one of: {', '.join(sorted(_CAMS_COVERAGE_ENTITY_TYPES))}."
            ),
        )

    until_dt = _parse_coverage_datetime(until) if until else datetime.now(UTC)
    since_dt = (
        _parse_coverage_datetime(since)
        if since
        else until_dt - timedelta(days=30)
    )
    if since_dt > until_dt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="since must be on or before until",
        )
    if until_dt - since_dt > timedelta(days=_MAX_COVERAGE_RANGE_DAYS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Range cannot exceed {_MAX_COVERAGE_RANGE_DAYS} days",
        )

    pilot_cases: tuple[str, ...] | None = None
    pilot_list: list[str] | None = None
    if pilot_case:
        normalized = pilot_case.strip().lower()
        pilot_cases = (normalized,)
        pilot_list = [normalized]

    from broker.historization import list_distinct_observation_times

    observed = await list_distinct_observation_times(
        session,
        entity_type=entity_type,
        pilot_cases=pilot_cases,
        since=since_dt,
        until=until_dt,
    )
    covered_slots = align_observed_slots(observed, step_hours=step_hours)
    raw = build_slot_coverage(
        since=since_dt,
        until=until_dt,
        covered_slots=covered_slots,
        step_hours=step_hours,
        include_timeline=include_timeline,
    )
    suggested = _sources_for_entity_type(entity_type)
    gaps = [
        CoverageGapItem(
            start=datetime.fromisoformat(item["start"]),
            end=datetime.fromisoformat(item["end"]),
            missing_slots=int(item["missing_slots"]),
            suggested_sources=suggested,
        )
        for item in raw["gaps"]
    ]
    timeline = [
        CoverageTimelinePoint(
            at=datetime.fromisoformat(point["at"]),
            status=point["status"],
        )
        for point in raw.get("timeline", [])
    ]
    return IngestionCoverageResponse(
        entity_type=entity_type,
        since=since_dt,
        until=until_dt,
        step_hours=step_hours,
        pilot_cases=pilot_list,
        expected_slots=int(raw["expected_slots"]),
        covered_slots=int(raw["covered_slots"]),
        missing_slots=int(raw["missing_slots"]),
        coverage_pct=float(raw["coverage_pct"]),
        gaps=gaps,
        timeline=timeline,
    )


@router.get("", response_model=PipelineListResponse)
async def list_pipelines(
    _user: Annotated[User, Depends(RequireAdmin)],
) -> PipelineListResponse:
    graphs = [
        PipelineGraphInfo(name=name, description=_GRAPH_DESCRIPTIONS.get(name))
        for name in list_graph_names()
    ]
    return PipelineListResponse(graphs=graphs)


@router.post("/backfill")
async def backfill_sources(
    body: BackfillRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> BackfillResponse | JobEnqueueResponse:
    try:
        config = BackfillConfig.from_cli(
            until=parse_backfill_datetime(body.until),
            end=parse_backfill_datetime(body.end),
            sources=tuple(body.sources),
            resume=body.resume,
            build_dataset=body.build_dataset,
            dataset_output=body.dataset_output,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if not sync:
        from tasks.ops import run_backfill as defer_backfill

        job_id = await defer_backfill.defer_async(payload=body.model_dump(mode="json"))
        return JobEnqueueResponse(
            job_id=job_id,
            task="pipelines:run_backfill",
            action="backfill",
        )

    try:
        result = await asyncio.to_thread(run_backfill, config)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Backfill failed: {exc}",
        ) from exc

    return backfill_response(config, result)


@router.post("/{graph_name}")
async def run_pipeline(
    graph_name: str,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> PipelineRunResponse | JobEnqueueResponse:
    if graph_name not in list_graph_names():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown pipeline graph: {graph_name}",
        )

    if not sync:
        from tasks.ops import run_pipeline_graph

        job_id = await run_pipeline_graph.defer_async(graph_name=graph_name)
        return JobEnqueueResponse(
            job_id=job_id,
            task="pipelines:run_pipeline_graph",
            action=graph_name,
        )

    try:
        await asyncio.to_thread(run_graph, graph_name)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Pipeline run failed: {exc}",
        ) from exc

    return PipelineRunResponse(graph=graph_name)
