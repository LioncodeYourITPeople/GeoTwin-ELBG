"""Bonobo ingestion pipeline routes."""

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from auth.models import User
from pipelines.run import list_graph_names, run_graph

from app.dependencies.roles import RequireAdmin

router = APIRouter(prefix="/pipelines", tags=["pipelines"])


class PipelineGraphInfo(BaseModel):
    name: str
    description: str | None = None


class PipelineListResponse(BaseModel):
    graphs: list[PipelineGraphInfo]


class PipelineRunResponse(BaseModel):
    graph: str
    status: str = "completed"


_GRAPH_DESCRIPTIONS: dict[str, str] = {
    "all": "Run every ingestion graph sequentially",
    "cams_demo": "CAMS ADS forecast to AirQualityObserved",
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


@router.post("/{graph_name}", response_model=PipelineRunResponse)
async def run_pipeline(
    graph_name: str,
    _user: Annotated[User, Depends(RequireAdmin)],
) -> PipelineRunResponse:
    if graph_name not in list_graph_names():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown pipeline graph: {graph_name}",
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
