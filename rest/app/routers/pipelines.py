"""Bonobo ingestion pipeline routes."""

import asyncio
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from auth.models import User
from pipelines.backfill.config import BackfillConfig, BackfillSource
from pipelines.backfill.orchestrator import BackfillResult, run_backfill
from pipelines.run import list_graph_names, run_graph

from app.dependencies.roles import RequireAdmin
from app.schemas.jobs import JobEnqueueResponse
from tasks.ops import run_backfill as defer_backfill
from tasks.ops import run_pipeline_graph

router = APIRouter(prefix="/pipelines", tags=["pipelines"])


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


class BackfillSourceSummary(BaseModel):
    slots_attempted: int | None = None
    slots_loaded: int | None = None
    slots_failed: int | None = None
    entities_loaded: int | None = None
    graphs_run: list[str] | None = None
    windows_processed: int | None = None
    items_loaded: int | None = None


class BackfillResponse(BaseModel):
    status: Literal["completed", "completed_with_errors"]
    started_at: datetime
    finished_at: datetime | None
    until: datetime
    end: datetime
    sources: list[str]
    errors: list[str]
    cams: BackfillSourceSummary | None = None
    cams_weather: BackfillSourceSummary | None = None
    static: BackfillSourceSummary | None = None
    sentinel: BackfillSourceSummary | None = None
    dataset_rows: dict[str, int] | None = None


_GRAPH_DESCRIPTIONS: dict[str, str] = {
    "all": "Run every ingestion graph sequentially",
    "cams_air_quality": "CAMS ADS forecast to AirQualityObserved",
    "cams_weather": "CAMS ADS meteorology to WeatherObserved",
    "cams_demo": "Combined CAMS air-quality then weather (manual convenience)",
    "eea_stations": "EEA reference stations to PointOfInterest",
    "osm_roads": "OSM road network summary sidecar",
    "eurostat_context": "Eurostat demographic snapshot sidecar",
    "sentinel_catalog": "Sentinel STAC metadata sidecar",
    "sentinel_openeo": "Sentinel openEO NDVI/NO2/aerosol/LST composites",
    "reference_geodata": "Reference vector layers (OSM, EEA, INSPIRE) to PostGIS",
    "scorpio_to_postgis": "Sync Scorpio entity locations to PostGIS for WFS",
}


@router.get("", response_model=PipelineListResponse)
async def list_pipelines(
    _user: Annotated[User, Depends(RequireAdmin)],
) -> PipelineListResponse:
    graphs = [
        PipelineGraphInfo(name=name, description=_GRAPH_DESCRIPTIONS.get(name))
        for name in list_graph_names()
    ]
    return PipelineListResponse(graphs=graphs)


def _parse_backfill_datetime(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _backfill_response(config: BackfillConfig, result: BackfillResult) -> BackfillResponse:
    cams_summary = None
    if result.cams is not None:
        cams_summary = BackfillSourceSummary(
            slots_attempted=result.cams.slots_attempted,
            slots_loaded=result.cams.slots_loaded,
            slots_failed=result.cams.slots_failed,
            entities_loaded=result.cams.entities_loaded,
        )
    cams_weather_summary = None
    if result.cams_weather is not None:
        cams_weather_summary = BackfillSourceSummary(
            slots_attempted=result.cams_weather.slots_attempted,
            slots_loaded=result.cams_weather.slots_loaded,
            slots_failed=result.cams_weather.slots_failed,
            entities_loaded=result.cams_weather.entities_loaded,
        )
    static_summary = None
    if result.static is not None:
        static_summary = BackfillSourceSummary(
            graphs_run=list(result.static.graphs_run),
            entities_loaded=result.static.entities_loaded,
        )
    sentinel_summary = None
    if result.sentinel is not None:
        sentinel_summary = BackfillSourceSummary(
            windows_processed=result.sentinel.windows_processed,
            items_loaded=result.sentinel.items_loaded,
        )
    status_value: Literal["completed", "completed_with_errors"] = (
        "completed_with_errors" if result.errors else "completed"
    )
    return BackfillResponse(
        status=status_value,
        started_at=result.started_at,
        finished_at=result.finished_at,
        until=config.until,
        end=config.end,
        sources=list(config.sources),
        errors=list(result.errors),
        cams=cams_summary,
        cams_weather=cams_weather_summary,
        static=static_summary,
        sentinel=sentinel_summary,
        dataset_rows=result.dataset_rows,
    )


@router.post("/backfill")
async def backfill_sources(
    body: BackfillRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    sync: bool = Query(False, description="Block until complete (tests/CLI)"),
) -> BackfillResponse | JobEnqueueResponse:
    try:
        config = BackfillConfig.from_cli(
            until=_parse_backfill_datetime(body.until),
            end=_parse_backfill_datetime(body.end),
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

    return _backfill_response(config, result)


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
