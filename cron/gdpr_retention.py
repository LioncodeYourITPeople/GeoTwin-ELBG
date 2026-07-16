"""GDPR retention job — purge expired grants and enforce data retention policies."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "storage"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [gdpr-retention] %(levelname)s %(message)s",
)
logger = logging.getLogger("gdpr_retention")


async def run() -> None:
    from db.gdpr import enforce_retention_policies, get_retention_months
    from db.session import AsyncSessionLocal

    dry_run = os.environ.get("RETENTION_DRY_RUN", "").lower() in {"1", "true", "yes"}
    months = get_retention_months()
    logger.info("Starting GDPR retention job (retention=%d months, dry_run=%s)", months, dry_run)
    async with AsyncSessionLocal() as session:
        summary = await enforce_retention_policies(
            session,
            retention_months=months,
            dry_run=dry_run,
        )
    logger.info("GDPR retention job complete: %s", summary)


if __name__ == "__main__":
    asyncio.run(run())
