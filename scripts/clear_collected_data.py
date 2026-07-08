#!/usr/bin/env python3
"""Remove ingested environmental data from Postgres and local derived artifacts."""

from __future__ import annotations

import argparse
import asyncio
import shutil
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from db.session import AsyncSessionLocal
from geotwin_paths import training_dataset_dir
from pipelines.backfill.checkpoint import checkpoint_path

# Ingestion and derived environmental tables. Governance and data-share tables
# are intentionally excluded.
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


def _clear_local_artifacts(*, dry_run: bool) -> list[str]:
    actions: list[str] = []
    checkpoint = checkpoint_path()
    dataset_dir = training_dataset_dir()

    if checkpoint.exists():
        actions.append(f"remove {checkpoint}")
        if not dry_run:
            checkpoint.unlink()

    if dataset_dir.exists():
        actions.append(f"clear {dataset_dir}/")
        if not dry_run:
            shutil.rmtree(dataset_dir)
            dataset_dir.mkdir(parents=True, exist_ok=True)

    return actions


async def _run(*, confirm: bool, dry_run: bool) -> int:
    async with AsyncSessionLocal() as session:
        counts = await _table_counts(session)

    total_rows = sum(counts.values())
    print("Collected data in Postgres:")
    for table, count in counts.items():
        print(f"  {table}: {count}")
    print(f"  total rows: {total_rows}")

    local_actions = _clear_local_artifacts(dry_run=True)
    if local_actions:
        print("\nLocal artifacts:")
        for action in local_actions:
            print(f"  {action}")

    if dry_run:
        print("\nDry run — no changes made.")
        return 0

    if not confirm:
        print(
            "\nRefusing to delete without --confirm. "
            "Example: make data.clear CONFIRM=1",
            file=sys.stderr,
        )
        return 1

    async with AsyncSessionLocal() as session:
        await _truncate_collected_data(session)

    cleared = _clear_local_artifacts(dry_run=False)
    print(f"\nDeleted {total_rows} rows from {len(COLLECTED_DATA_TABLES)} tables.")
    for action in cleared:
        print(f"  {action}")
    print("Collected data cleared. Re-run backfill or ingestion pipelines to repopulate.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Clear ingested environmental data from Postgres and local artifacts.",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Required to perform deletion (also set CONFIRM=1 via make data.clear)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print row counts and planned file removals without deleting",
    )
    args = parser.parse_args(argv)
    return asyncio.run(_run(confirm=args.confirm, dry_run=args.dry_run))


if __name__ == "__main__":
    sys.exit(main())
