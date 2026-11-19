"""Preview and clear ingested environmental data (Postgres + local artifacts)."""

from __future__ import annotations

import shutil
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from db.session import AsyncSessionLocal
from geotwin_paths import training_dataset_dir
from pipelines.backfill.checkpoint import checkpoint_path

COLLECTED_DATA_TABLES: tuple[str, ...] = (
    "environmental_raster_tiles",
    "environmental_raster_layers",
    "ngsi_observation_history",
    "reference_osm_roads",
    "reference_landuse",
    "reference_admin_boundaries",
    "scorpio_locations",
    "ml_inference_runs",
    "ml_scenario_runs",
)

COLLECTED_DATA_CLEAR_PHRASE = "DELETE COLLECTED DATA"


@dataclass(frozen=True, slots=True)
class CollectedDataPreview:
    table_counts: dict[str, int]
    total_rows: int
    local_artifact_actions: list[str]


@dataclass(frozen=True, slots=True)
class CollectedDataClearResult:
    rows_deleted: int
    tables_truncated: int
    local_artifact_actions: list[str]


async def _table_counts(session: AsyncSession) -> dict[str, int]:
    counts: dict[str, int] = {}
    for table in COLLECTED_DATA_TABLES:
        result = await session.execute(text(f"SELECT count(*) FROM {table}"))
        counts[table] = int(result.scalar_one() or 0)
    return counts


async def _truncate_collected_data(session: AsyncSession) -> None:
    table_list = ", ".join(COLLECTED_DATA_TABLES)
    await session.execute(
        text(f"TRUNCATE TABLE {table_list} RESTART IDENTITY CASCADE"),
    )
    await session.commit()


def _planned_local_artifact_actions() -> list[str]:
    actions: list[str] = []
    checkpoint = checkpoint_path()
    dataset_dir = training_dataset_dir()

    if checkpoint.exists():
        actions.append(f"remove {checkpoint}")
    if dataset_dir.exists():
        actions.append(f"clear {dataset_dir}/")
    return actions


def _clear_local_artifacts() -> list[str]:
    actions: list[str] = []
    checkpoint = checkpoint_path()
    dataset_dir = training_dataset_dir()

    if checkpoint.exists():
        actions.append(f"remove {checkpoint}")
        checkpoint.unlink()

    if dataset_dir.exists():
        actions.append(f"clear {dataset_dir}/")
        shutil.rmtree(dataset_dir)
        dataset_dir.mkdir(parents=True, exist_ok=True)

    return actions


async def preview_collected_data() -> CollectedDataPreview:
    async with AsyncSessionLocal() as session:
        counts = await _table_counts(session)
    return CollectedDataPreview(
        table_counts=counts,
        total_rows=sum(counts.values()),
        local_artifact_actions=_planned_local_artifact_actions(),
    )


async def clear_collected_data() -> CollectedDataClearResult:
    async with AsyncSessionLocal() as session:
        counts = await _table_counts(session)
        total_rows = sum(counts.values())
        await _truncate_collected_data(session)

    cleared_local = _clear_local_artifacts()
    return CollectedDataClearResult(
        rows_deleted=total_rows,
        tables_truncated=len(COLLECTED_DATA_TABLES),
        local_artifact_actions=cleared_local,
    )