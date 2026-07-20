"""Open data catalog routes (DCAT-AP 3.0 metadata)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from catalog.dcat import (
    AccessLevel,
    DatasetManifest,
    Distribution,
    filter_datasets,
    get_dataset,
    list_datasets,
    load_manifest,
    resolve_distribution_url,
    spatial_coverage_wkt,
    to_dcat_catalog,
)
from catalog.model_cards import enrich_model_card
from catalog.prov import dataset_provenance
from files.exceptions import FileStorageNotConfiguredError, FileStorageOperationError
from files.service import garage_is_configured, list_objects_by_prefix
from sharing.access import can_access_dataset

from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAuthenticated

router = APIRouter(prefix="/catalog", tags=["catalog"])


class DistributionItem(BaseModel):
    id: str
    title: str
    format: str
    media_type: str
    kind: str
    url: str


class DatasetItem(BaseModel):
    id: str
    name: str
    title: str
    title_el: str | None = None
    description: str
    upstream_source: str
    upstream_url: str
    license_id: str
    license_uri: str
    access_level: str
    owner_pilot: str | None = None
    policy_id: str | None = None
    themes: list[str] = Field(default_factory=list)
    formats: list[str] = Field(default_factory=list)
    pilot_cases: list[str] = Field(default_factory=list)
    pipeline_graph: str | None = None
    pipeline_job_id: str | None = None
    cron_schedule: str | None = None
    accrual_periodicity: str | None = None
    update_frequency_label: str | None = None
    ngsi_entity_type: str | None = None
    storage_prefix: str | None = None
    spatial_coverage: str
    ai_generated: bool = False
    model_card: dict[str, Any] | None = None
    distributions: list[DistributionItem] = Field(default_factory=list)


class DatasetListResponse(BaseModel):
    items: list[DatasetItem]
    total: int


class SidecarItem(BaseModel):
    key: str
    public_url: str
    content_length: int | None = None


class SidecarListResponse(BaseModel):
    dataset_id: str
    prefix: str
    items: list[SidecarItem]
    total: int


def _serialize_distribution(
    dist: Distribution,
    dataset: DatasetManifest,
) -> DistributionItem:
    return DistributionItem(
        id=dist.id,
        title=dist.title,
        format=dist.format,
        media_type=dist.media_type,
        kind=dist.kind.value,
        url=resolve_distribution_url(dist, dataset=dataset),
    )


def _serialize_dataset(dataset: DatasetManifest) -> DatasetItem:
    return DatasetItem(
        id=dataset.id,
        name=dataset.name,
        title=dataset.title,
        title_el=dataset.title_el,
        description=dataset.description.strip(),
        upstream_source=dataset.upstream_source,
        upstream_url=dataset.upstream_url,
        license_id=dataset.license_id,
        license_uri=dataset.license_uri,
        access_level=dataset.access_level.value,
        owner_pilot=dataset.owner_pilot,
        policy_id=dataset.policy_id,
        themes=dataset.themes,
        formats=dataset.formats,
        pilot_cases=dataset.pilot_cases,
        pipeline_graph=dataset.pipeline_graph,
        pipeline_job_id=dataset.pipeline_job_id,
        cron_schedule=dataset.cron_schedule,
        accrual_periodicity=dataset.accrual_periodicity,
        update_frequency_label=dataset.update_frequency_label,
        ngsi_entity_type=dataset.ngsi_entity_type,
        storage_prefix=dataset.storage_prefix,
        spatial_coverage=spatial_coverage_wkt(),
        ai_generated=dataset.ai_generated,
        model_card=enrich_model_card(dataset.id, dataset.model_card),
        distributions=[_serialize_distribution(d, dataset) for d in dataset.distributions],
    )


def _list_response(
    datasets: list[DatasetManifest],
) -> DatasetListResponse:
    items = [_serialize_dataset(ds) for ds in datasets]
    return DatasetListResponse(items=items, total=len(items))


def _apply_filters(
    datasets: list[DatasetManifest],
    *,
    q: str | None,
    theme: str | None,
    format_: str | None,
    pilot_case: str | None,
    upstream_source: str | None,
    access_levels: set[AccessLevel],
) -> list[DatasetManifest]:
    return filter_datasets(
        datasets,
        q=q,
        theme=theme,
        format_=format_,
        pilot_case=pilot_case,
        upstream_source=upstream_source,
        access_levels=access_levels,
    )


@router.get("/datasets", response_model=DatasetListResponse)
async def list_open_datasets(
    q: str | None = None,
    theme: str | None = None,
    format: str | None = Query(default=None, alias="format"),
    pilot_case: str | None = None,
    upstream_source: str | None = None,
) -> DatasetListResponse:
    """List open datasets (public, no authentication required)."""
    datasets = _apply_filters(
        list_datasets(),
        q=q,
        theme=theme,
        format_=format,
        pilot_case=pilot_case,
        upstream_source=upstream_source,
        access_levels={AccessLevel.OPEN},
    )
    return _list_response(datasets)


@router.get("/datasets/all", response_model=DatasetListResponse)
async def list_all_datasets(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    q: str | None = None,
    theme: str | None = None,
    format: str | None = Query(default=None, alias="format"),
    pilot_case: str | None = None,
    upstream_source: str | None = None,
) -> DatasetListResponse:
    """List all datasets including restricted (authenticated, grant-aware)."""
    datasets = _apply_filters(
        list_datasets(),
        q=q,
        theme=theme,
        format_=format,
        pilot_case=pilot_case,
        upstream_source=upstream_source,
        access_levels={AccessLevel.OPEN, AccessLevel.RESTRICTED},
    )
    visible: list[DatasetManifest] = []
    for dataset in datasets:
        decision = await can_access_dataset(session, user, dataset.id)
        if decision.allowed:
            visible.append(dataset)
    return _list_response(visible)


@router.get("/datasets/{dataset_id}/sidecars", response_model=SidecarListResponse)
async def list_dataset_sidecars(dataset_id: str) -> SidecarListResponse:
    """List Garage JSON sidecars for an open dataset (public)."""
    dataset = get_dataset(dataset_id)
    if dataset is None or dataset.access_level != AccessLevel.OPEN:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset not found: {dataset_id}",
        )
    prefix = dataset.storage_prefix
    if not prefix:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset has no storage prefix: {dataset_id}",
        )
    if not garage_is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Garage is not configured",
        )

    try:
        objects = await list_objects_by_prefix(prefix)
    except FileStorageNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except FileStorageOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    items = [
        SidecarItem(
            key=obj.key,
            public_url=obj.public_url or "",
            content_length=obj.content_length,
        )
        for obj in objects
        if obj.public_url
    ]
    return SidecarListResponse(
        dataset_id=dataset.id,
        prefix=prefix,
        items=items,
        total=len(items),
    )


@router.get("/datasets/{dataset_id}/provenance")
async def read_dataset_provenance(dataset_id: str) -> dict[str, Any]:
    """Return a W3C PROV-O JSON-LD bundle for a catalogued dataset.

    Open and restricted datasets are public (lineage only — not distributions).
    Confidential datasets stay hidden.
    """
    dataset = get_dataset(dataset_id)
    if dataset is None or dataset.access_level == AccessLevel.CONFIDENTIAL:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset not found: {dataset_id}",
        )
    return dataset_provenance(dataset)


@router.get("/datasets/{dataset_id}", response_model=DatasetItem)
async def read_open_dataset(dataset_id: str) -> DatasetItem:
    """Return a single open dataset by id or name (public)."""
    dataset = get_dataset(dataset_id)
    if dataset is None or dataset.access_level != AccessLevel.OPEN:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset not found: {dataset_id}",
        )
    return _serialize_dataset(dataset)


def catalog_jsonld() -> dict[str, Any]:
    """Build DCAT-AP catalog document (used by root-level export routes)."""
    return to_dcat_catalog(load_manifest())


def check_catalog_health() -> str:
    """Verify manifest loads; returns 'ok' or raises."""
    load_manifest()
    return "ok"
