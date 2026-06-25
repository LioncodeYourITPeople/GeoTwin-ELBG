"""Aggregate platform counts for the dashboard home page."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from broker.context import GEOTWIN_ENTITY_TYPES, GEOTWIN_SUPPORTED_MODELS
from broker.exceptions import BrokerError
from broker.schemas import EntityQuery
from broker.service import broker_is_configured, query_entities
from catalog.dcat import AccessLevel, list_datasets
from cron.schedules import INGESTION_JOBS
from db.raster_layers import count_raster_layers, count_raster_layers_by_indicator
from broker.historization import count_observations_by_entity_type
from geotwin_paths import lstm_model_dir, random_forest_model_dir, training_dataset_dir
from pipelines.run import list_graph_names

from app.routers.ml import _ML_JOBS


class OverviewStatRow(BaseModel):
    id: str
    label: str
    value: int | str
    href: str | None = None


class OverviewStatGroup(BaseModel):
    id: str
    title: str
    description: str | None = None
    href: str | None = None
    rows: list[OverviewStatRow]


class PlatformOverviewResponse(BaseModel):
    groups: list[OverviewStatGroup]


def _artifact_ready(path: Path) -> bool:
    return path.exists()


def _lstm_ready() -> bool:
    model_dir = lstm_model_dir()
    manifest = model_dir / "prediction_manifest.json"
    if manifest.exists():
        return True
    return (model_dir / "training_meta.json").exists()


def _dataset_rows() -> list[OverviewStatRow]:
    datasets = [
        dataset
        for dataset in list_datasets()
        if dataset.access_level == AccessLevel.OPEN
    ]
    rows = [
        OverviewStatRow(
            id=dataset.id,
            label=dataset.title,
            value=1,
            href="/catalog",
        )
        for dataset in datasets
    ]
    rows.append(
        OverviewStatRow(
            id="datasets-total",
            label="Total open datasets",
            value=len(datasets),
            href="/catalog",
        ),
    )
    return rows


def _ingestion_rows() -> list[OverviewStatRow]:
    rows = [
        OverviewStatRow(
            id=job.job_id,
            label=job.description,
            value=job.schedule,
            href="/health",
        )
        for job in INGESTION_JOBS
    ]
    rows.append(
        OverviewStatRow(
            id="pipelines-total",
            label="Bonobo pipeline graphs",
            value=len(list_graph_names()) - 1,
            href="/tests/pipelines",
        ),
    )
    return rows


def _model_rows() -> list[OverviewStatRow]:
    rows: list[OverviewStatRow] = []
    for model in GEOTWIN_SUPPORTED_MODELS:
        status = model.get("status", "core")
        rows.append(
            OverviewStatRow(
                id=f"model-{model['type']}",
                label=str(model["type"]),
                value="core" if status == "core" else "planned",
                href="/flow-test",
            ),
        )
    return rows


def _ml_rows() -> list[OverviewStatRow]:
    dataset_ready = _artifact_ready(training_dataset_dir() / "dataset_manifest.json")
    lstm_ready = _lstm_ready()
    rf_ready = _artifact_ready(random_forest_model_dir() / "metrics.json")

    return [
        OverviewStatRow(
            id="ml-dataset",
            label="Training dataset",
            value="ready" if dataset_ready else "not built",
            href="/ml",
        ),
        OverviewStatRow(
            id="ml-lstm",
            label="LSTM forecaster",
            value="trained" if lstm_ready else "not trained",
            href="/ml",
        ),
        OverviewStatRow(
            id="ml-random-forest",
            label="Random Forest risk classifier",
            value="trained" if rf_ready else "not trained",
            href="/ml",
        ),
        OverviewStatRow(
            id="ml-jobs",
            label="Batch job endpoints",
            value=len(_ML_JOBS),
            href="/ml",
        ),
    ]


async def _entity_rows(session: AsyncSession) -> list[OverviewStatRow]:
    historized = await count_observations_by_entity_type(session)
    live_counts: dict[str, int | str] = {}

    if broker_is_configured():
        for entity_type in GEOTWIN_ENTITY_TYPES:
            try:
                entities = await query_entities(
                    EntityQuery(type=entity_type, limit=1000),
                )
                live_counts[entity_type] = len(entities)
            except BrokerError:
                live_counts[entity_type] = "unavailable"
    else:
        for entity_type in GEOTWIN_ENTITY_TYPES:
            live_counts[entity_type] = "not configured"

    rows: list[OverviewStatRow] = []
    for entity_type in GEOTWIN_ENTITY_TYPES:
        live = live_counts.get(entity_type, 0)
        historized_count = historized.get(entity_type, 0)
        rows.append(
            OverviewStatRow(
                id=f"entity-{entity_type}",
                label=entity_type,
                value=f"{live} live · {historized_count} historized",
                href="/flow-test",
            ),
        )
    return rows


async def _layer_rows(session: AsyncSession) -> list[OverviewStatRow]:
    by_indicator = await count_raster_layers_by_indicator(session)
    total = await count_raster_layers(session)

    rows = [
        OverviewStatRow(
            id=f"layer-{indicator}",
            label=indicator,
            value=count,
            href="/map",
        )
        for indicator, count in by_indicator.items()
    ]
    rows.append(
        OverviewStatRow(
            id="layers-total",
            label="Total raster layers",
            value=total,
            href="/map",
        ),
    )
    return rows



async def build_platform_overview(session: AsyncSession) -> PlatformOverviewResponse:
    groups = [
        OverviewStatGroup(
            id="datasets",
            title="Open datasets",
            description="DCAT-AP catalog entries published by GeoTwin",
            href="/catalog",
            rows=_dataset_rows(),
        ),
        OverviewStatGroup(
            id="entities",
            title="NGSI-LD entity types",
            description="Live Scorpio entities and TimescaleDB historized observations",
            href="/flow-test",
            rows=await _entity_rows(session),
        ),
        OverviewStatGroup(
            id="layers",
            title="Raster layers",
            description="Sentinel openEO environmental indicator composites",
            href="/map",
            rows=await _layer_rows(session),
        ),
        OverviewStatGroup(
            id="data-models",
            title="FIWARE Smart Data Models",
            description="Supported NGSI-LD entity schemas in the platform",
            href="/flow-test",
            rows=_model_rows(),
        ),
        OverviewStatGroup(
            id="ml",
            title="Machine learning",
            description="Training artifacts and batch job endpoints",
            href="/ml",
            rows=_ml_rows(),
        ),
        OverviewStatGroup(
            id="ingestion",
            title="Ingestion jobs",
            description="Scheduled cron pipelines and upstream sources",
            href="/health",
            rows=_ingestion_rows(),
        ),
    ]
    return PlatformOverviewResponse(groups=groups)
