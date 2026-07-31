"""External data source proxy routes."""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from auth.models import User
from sources.cams.models import CamsRetrieveRequest
from sources.cams.service import (
    fetch_pilot_observations,
    get_task,
    list_datasets,
    submit_retrieve,
)
from sources.copernicus.service import search_sentinel2, search_sentinel5p
from sources.eea.service import query_air_quality_stations
from sources.eurostat.service import get_dataset, search_datasets
from sources.exceptions import SourceError
from sources.fastapi import source_http_exception
from sources.health import check_all_sources_report, check_source
from sources.models import GeoBBox, TimeRange
from sources.openeo.models import OpenEoProcessGraph
from sources.openeo.service import (
    create_batch_job,
    get_job,
    list_job_results,
    list_collections,
)
from sources.openeo.graphs import build_indicator_graph
from sources.pilot_regions import PILOT_REGIONS
from sources.pilot_regions import PilotRegion
from sources.osm.service import fetch_roads_in_bbox, geocode, reverse_geocode
from sources.pilot_regions import PILOT_BBOX, PILOT_COUNTRY_CODES
from sources.registry import external_api_sources, get_reference, list_references

from app.dependencies.roles import RequireAuthenticated, RequireOperator

router = APIRouter(prefix="/sources", tags=["sources"])


class SourceReferenceResponse(BaseModel):
    id: str
    name: str
    url: str
    description: str = ""
    configured: bool | None = None
    reachable: bool | None = None
    detail: str | None = None


class SourceListResponse(BaseModel):
    sources: list[SourceReferenceResponse]


class OpenEoJobRequest(BaseModel):
    process_graph: dict[str, Any]
    title: str = "geotwin-job"


class OpenEoIndicatorRequest(BaseModel):
    pilot_region: str = "nestos"
    composite_days: int | None = None
    title: str | None = None


def _handle_source(exc: SourceError) -> HTTPException:
    return source_http_exception(exc)


@router.get("", response_model=SourceListResponse)
async def list_sources(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> SourceListResponse:
    health_rows = {
        row["source_id"]: row
        for row in await check_all_sources_report(probe=False)
        if isinstance(row.get("source_id"), str)
    }
    sources: list[SourceReferenceResponse] = []
    for ref in external_api_sources():
        health = health_rows.get(ref.id, {})
        sources.append(
            SourceReferenceResponse(
                id=ref.id,
                name=ref.name,
                url=ref.url,
                description=ref.description,
                configured=health.get("configured"),
                reachable=health.get("reachable"),
                detail=health.get("detail"),
            ),
        )
    return SourceListResponse(sources=sources)


@router.get("/registry", response_model=list[SourceReferenceResponse])
async def list_source_registry(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> list[SourceReferenceResponse]:
    return [
        SourceReferenceResponse(
            id=ref.id,
            name=ref.name,
            url=ref.url,
            description=ref.description,
        )
        for ref in list_references()
    ]


@router.get("/{source_id}/health", response_model=SourceReferenceResponse)
async def read_source_health(
    source_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> SourceReferenceResponse:
    ref = get_reference(source_id)
    if ref is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown source: {source_id}",
        )
    health = await check_source(source_id)
    return SourceReferenceResponse(
        id=ref.id,
        name=ref.name,
        url=ref.url,
        description=ref.description,
        configured=health.configured,
        reachable=health.reachable,
        detail=health.detail,
    )


@router.get("/cams/datasets")
async def read_cams_datasets(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> list[dict[str, Any]]:
    try:
        datasets = await list_datasets()
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return [dataset.model_dump() for dataset in datasets]


@router.get("/cams/pilot-observations")
async def read_cams_pilot_observations(
    _user: Annotated[User, Depends(RequireOperator)],
) -> list[dict[str, Any]]:
    try:
        observations = await fetch_pilot_observations()
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return [observation.model_dump() for observation in observations]


@router.post("/cams/retrieve")
async def create_cams_retrieve_task(
    request: CamsRetrieveRequest,
    _user: Annotated[User, Depends(RequireOperator)],
) -> dict[str, Any]:
    try:
        task = await submit_retrieve(request)
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return task.model_dump()


@router.get("/cams/tasks/{task_id}")
async def read_cams_task(
    task_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    try:
        task = await get_task(task_id)
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return task.model_dump()


@router.get("/eea/stations")
async def read_eea_stations(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    west: float | None = None,
    south: float | None = None,
    east: float | None = None,
    north: float | None = None,
    countries: list[str] | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
) -> dict[str, Any]:
    # Optional bbox: municipal PILOT_BBOX has no in-region stations (nearest
    # reference sites sit outside Nestos/Sandanski). Default is country filter only.
    bbox_parts = (west, south, east, north)
    bbox: GeoBBox | None
    if all(v is not None for v in bbox_parts):
        assert west is not None and south is not None and east is not None and north is not None
        bbox = GeoBBox(west=west, south=south, east=east, north=north)
    elif any(v is not None for v in bbox_parts):
        raise HTTPException(
            status_code=400,
            detail="Provide all of west, south, east, north or omit bbox entirely",
        )
    else:
        bbox = None
    try:
        result = await query_air_quality_stations(
            bbox,
            countries=countries or list(PILOT_COUNTRY_CODES),
            limit=limit,
        )
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return result.model_dump()


@router.get("/eurostat/datasets/search")
async def search_eurostat_datasets(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    q: str = Query(min_length=1),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[dict[str, Any]]:
    try:
        datasets = await search_datasets(q, limit=limit)
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return [dataset.model_dump() for dataset in datasets]


@router.get("/eurostat/datasets/{dataset_code}")
async def read_eurostat_dataset(
    dataset_code: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
    time: str | None = None,
) -> dict[str, Any]:
    filters = {"time": time} if time else None
    try:
        observation = await get_dataset(dataset_code, filters=filters)
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return observation.model_dump()


@router.get("/osm/geocode")
async def read_osm_geocode(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    q: str = Query(min_length=1),
    limit: int = Query(default=5, ge=1, le=50),
) -> list[dict[str, Any]]:
    try:
        results = await geocode(q, limit=limit)
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return [result.model_dump() for result in results]


@router.get("/osm/reverse-geocode")
async def read_osm_reverse_geocode(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    lat: float,
    lon: float,
) -> dict[str, Any] | None:
    try:
        result = await reverse_geocode(lat, lon)
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return result.model_dump() if result is not None else None


@router.get("/osm/roads")
async def read_osm_roads(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    west: float | None = None,
    south: float | None = None,
    east: float | None = None,
    north: float | None = None,
) -> dict[str, Any]:
    bbox = GeoBBox(
        west=west if west is not None else PILOT_BBOX.west,
        south=south if south is not None else PILOT_BBOX.south,
        east=east if east is not None else PILOT_BBOX.east,
        north=north if north is not None else PILOT_BBOX.north,
    )
    try:
        result = await fetch_roads_in_bbox(bbox)
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return result.model_dump()


@router.get("/copernicus/sentinel-2/search")
async def search_copernicus_sentinel2(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    west: float,
    south: float,
    east: float,
    north: float,
    start: datetime,
    end: datetime,
    limit: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    try:
        result = await search_sentinel2(
            GeoBBox(west=west, south=south, east=east, north=north),
            TimeRange(start=start, end=end),
            limit=limit,
        )
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return result.model_dump()


@router.get("/copernicus/sentinel-5p/search")
async def search_copernicus_sentinel5p(
    _user: Annotated[User, Depends(RequireAuthenticated)],
    west: float,
    south: float,
    east: float,
    north: float,
    start: datetime,
    end: datetime,
    limit: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    try:
        result = await search_sentinel5p(
            GeoBBox(west=west, south=south, east=east, north=north),
            TimeRange(start=start, end=end),
            limit=limit,
        )
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return result.model_dump()


@router.get("/openeo/collections")
async def read_openeo_collections(
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> list[dict[str, Any]]:
    try:
        collections = await list_collections()
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return [collection.model_dump() for collection in collections]


@router.post("/openeo/jobs")
async def create_openeo_job(
    body: OpenEoJobRequest,
    _user: Annotated[User, Depends(RequireOperator)],
) -> dict[str, Any]:
    try:
        job = await create_batch_job(
            OpenEoProcessGraph(graph=body.process_graph),
            title=body.title,
        )
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return job.model_dump()


@router.get("/openeo/jobs/{job_id}")
async def read_openeo_job(
    job_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    try:
        job = await get_job(job_id)
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return job.model_dump()


@router.get("/openeo/jobs/{job_id}/results")
async def read_openeo_job_results(
    job_id: str,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> dict[str, Any]:
    try:
        results = await list_job_results(job_id)
    except SourceError as exc:
        raise _handle_source(exc) from exc
    return results.model_dump()


@router.post("/openeo/indicators/{indicator}")
async def create_openeo_indicator_job(
    indicator: str,
    body: OpenEoIndicatorRequest,
    _user: Annotated[User, Depends(RequireOperator)],
) -> dict[str, Any]:
    region = _pilot_region(body.pilot_region)
    try:
        graph = build_indicator_graph(
            indicator,
            region.bbox,
            composite_days=body.composite_days or 30,
        )
        title = body.title or f"geotwin-{indicator}-{region.region_id}"
        job = await create_batch_job(graph, title=title)
    except SourceError as exc:
        raise _handle_source(exc) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return job.model_dump()


def _pilot_region(region_id: str) -> PilotRegion:
    for region in PILOT_REGIONS:
        if region.region_id == region_id:
            return region
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unknown pilot region: {region_id}",
    )
