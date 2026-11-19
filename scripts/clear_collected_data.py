#!/usr/bin/env python3
"""Remove ingested environmental data from Postgres and local derived artifacts."""

from __future__ import annotations

import argparse
import asyncio
import sys

from db.collected_data_clear import (
    COLLECTED_DATA_TABLES,
    clear_collected_data,
    preview_collected_data,
)


async def _run(*, confirm: bool, dry_run: bool) -> int:
    preview = await preview_collected_data()

    print("Collected data in Postgres:")
    for table in COLLECTED_DATA_TABLES:
        count = preview.table_counts.get(table, 0)
        print(f"  {table}: {count}")
    print(f"  total rows: {preview.total_rows}")

    if preview.local_artifact_actions:
        print("\nLocal artifacts:")
        for action in preview.local_artifact_actions:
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

    result = await clear_collected_data()
    print(
        f"\nDeleted {result.rows_deleted} rows from {result.tables_truncated} tables.",
    )
    for action in result.local_artifact_actions:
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