"""CLI for scheduled municipal report generation."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from auth.models import User
from auth.pilot_scope import municipality_label
from ml.data.async_bridge import run_with_session
from sources.pilot_regions import PILOT_REGIONS

from app.municipal_reports import generate_municipal_report

logger = logging.getLogger(__name__)


def _system_user() -> User:
    return User(
        sub="system-cron",
        username="system",
        roles=frozenset({"admin"}),
    )


async def _generate_all_reports() -> int:
    user = _system_user()
    generated = 0
    for region in PILOT_REGIONS:
        pilot_case = region.region_id

        async def _run(session, *, case: str = pilot_case):
            return await generate_municipal_report(session, user, pilot_case=case)

        entry = await run_with_session(_run)
        logger.info(
            "Generated report for %s (%s): %s",
            municipality_label(region.region_id),
            region.region_id,
            entry.storage_key,
        )
        generated += 1
    return generated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GeoTwin municipal report generator")
    parser.add_argument(
        "command",
        nargs="?",
        default="generate-all",
        choices=["generate-all"],
        help="Report generation command",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.command == "generate-all":
        count = asyncio.run(_generate_all_reports())
        print(f"[reports] Generated {count} municipal report(s).")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
