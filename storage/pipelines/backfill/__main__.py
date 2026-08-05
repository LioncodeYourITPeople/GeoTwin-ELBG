"""CLI for historical source backfill."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import UTC, datetime

from pipelines.backfill.config import BackfillConfig, BackfillSource, default_until
from pipelines.backfill.orchestrator import run_backfill


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _parse_sources(raw: str) -> tuple[BackfillSource, ...]:
    parts = tuple(item.strip() for item in raw.split(",") if item.strip())
    allowed = {"cams", "cams-weather", "static", "sentinel", "all"}
    unknown = set(parts) - allowed
    if unknown:
        raise argparse.ArgumentTypeError(
            f"Unknown sources: {', '.join(sorted(unknown))}. "
            f"Allowed: {', '.join(sorted(allowed))}",
        )
    return parts  # type: ignore[return-value]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Backfill historical environmental data from configured sources "
            "for ML model training."
        ),
    )
    parser.add_argument(
        "--until",
        type=_parse_datetime,
        default=None,
        help="Earliest timestamp to backfill (default: 1 year ago)",
    )
    parser.add_argument(
        "--end",
        type=_parse_datetime,
        default=None,
        help="Latest timestamp to backfill (default: now)",
    )
    parser.add_argument(
        "--sources",
        type=_parse_sources,
        default="all",
        help=(
            "Comma-separated sources: cams, cams-weather, static, sentinel, all "
            "(default: all)"
        ),
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Ignore CAMS AQ/weather checkpoints and start from --until",
    )
    parser.add_argument(
        "--build-dataset",
        action="store_true",
        help="Rebuild the ML training dataset after backfill completes",
    )
    parser.add_argument(
        "--dataset-output",
        default=None,
        help="Optional output directory for build-dataset",
    )
    parser.add_argument(
        "--cams-delay",
        type=float,
        default=2.0,
        help="Seconds to wait between live CAMS ADS requests (default: 2)",
    )
    parser.add_argument(
        "--cams-timeout",
        type=float,
        default=3600.0,
        help="Seconds to wait for each CAMS ADS retrieve job (default: 3600)",
    )
    parser.add_argument(
        "--cams-poll-interval",
        type=float,
        default=15.0,
        help="Seconds between CAMS ADS job status polls during backfill (default: 15)",
    )
    parser.add_argument(
        "--cams-retries",
        type=int,
        default=3,
        help="Retries per slot after transient CAMS timeouts (default: 3)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable summary",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = build_parser().parse_args(argv)

    config = BackfillConfig.from_cli(
        until=args.until,
        end=args.end,
        sources=args.sources,
        resume=not args.no_resume,
        build_dataset=args.build_dataset,
        dataset_output=args.dataset_output,
        cams_request_delay_seconds=args.cams_delay,
        cams_poll_interval=args.cams_poll_interval,
        cams_poll_timeout=args.cams_timeout,
        cams_slot_retries=args.cams_retries,
    )

    result = run_backfill(config)

    if args.json:
        payload = {
            "status": result.status,
            "started_at": result.started_at.isoformat(),
            "finished_at": result.finished_at.isoformat() if result.finished_at else None,
            "until": config.until.isoformat(),
            "end": config.end.isoformat(),
            "sources": list(config.normalized_sources()),
            "errors": result.errors,
            "cams": None if result.cams is None else result.cams.__dict__,
            "cams_weather": (
                None if result.cams_weather is None else result.cams_weather.__dict__
            ),
            "static": None if result.static is None else result.static.__dict__,
            "sentinel": None if result.sentinel is None else result.sentinel.__dict__,
            "dataset_rows": result.dataset_rows,
        }
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"Backfill {result.status}: "
            f"{config.until.isoformat()} -> {config.end.isoformat()}",
        )
        if result.cams:
            skipped = getattr(result.cams, "slots_skipped", 0)
            skipped_note = f", {skipped} skipped (unpublished)" if skipped else ""
            print(
                f"  CAMS AQ: {result.cams.slots_loaded}/{result.cams.slots_attempted} slots, "
                f"{result.cams.entities_loaded} entities{skipped_note}",
            )
        if result.cams_weather:
            skipped = getattr(result.cams_weather, "slots_skipped", 0)
            skipped_note = f", {skipped} skipped (unpublished)" if skipped else ""
            print(
                f"  CAMS weather: {result.cams_weather.slots_loaded}/"
                f"{result.cams_weather.slots_attempted} slots, "
                f"{result.cams_weather.entities_loaded} entities{skipped_note}",
            )
        if result.static:
            print(f"  Static graphs: {', '.join(result.static.graphs_run)}")
        if result.sentinel:
            skipped = getattr(result.sentinel, "items_skipped", 0)
            skipped_note = f", {skipped} skipped (already catalogued)" if skipped else ""
            print(
                f"  Sentinel: {result.sentinel.items_loaded} items "
                f"across {result.sentinel.windows_processed} windows{skipped_note}",
            )
        if result.dataset_rows:
            print(
                "  Dataset rows: "
                f"train={result.dataset_rows['train']} "
                f"val={result.dataset_rows['val']} "
                f"test={result.dataset_rows['test']}",
            )
        for error in result.errors:
            print(f"  Error: {error}")

    return 1 if result.errors else 0


if __name__ == "__main__":
    sys.exit(main())
