"""Catalog-aware retention job (dry-run capable)."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "storage"))

logger = logging.getLogger("geotwin.retention")


async def run_retention(*, dry_run: bool = False) -> dict[str, object]:
    from catalog.dcat import load_manifest
    from db.gdpr import enforce_retention_policies, get_retention_months
    from db.session import AsyncSessionLocal

    months = get_retention_months()
    manifest = load_manifest()
    catalog_policies = [
        {
            "id": ds.id,
            "retention_days": ds.retention_days,
            "contains_pii": ds.contains_pii,
        }
        for ds in manifest.datasets
        if ds.retention_days is not None
    ]

    async with AsyncSessionLocal() as session:
        summary = await enforce_retention_policies(
            session,
            retention_months=months,
            dry_run=dry_run,
        )

    payload = {
        "dry_run": dry_run,
        "retention_months": months,
        "catalog_retention_policies": catalog_policies,
        "actions": summary,
    }
    logger.info("Retention job complete: %s", payload)
    return payload


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [retention] %(message)s")
    dry_run = os.environ.get("RETENTION_DRY_RUN", "").lower() in {"1", "true", "yes"}
    asyncio.run(run_retention(dry_run=dry_run))


if __name__ == "__main__":
    main()
