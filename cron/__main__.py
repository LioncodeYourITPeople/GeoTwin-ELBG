from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime

from cron.config import resolve_runtime
from cron.daemon import (
    IngestionScheduler,
    SchedulerError,
    scheduler_status,
    start_scheduler,
    stop_scheduler,
)
from cron.schedules import GDPR_JOBS, INGESTION_JOBS, get_gdpr_job, get_job, next_run, validate_schedules


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m cron",
        description="GeoTwin ingestion scheduler — runs Bonobo pipelines on cron schedules",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    start = subparsers.add_parser("start", help="Start the scheduler in the background")
    start.add_argument(
        "--foreground",
        action="store_true",
        help="Stay attached to the terminal (do not daemonize)",
    )
    start.add_argument(
        "--python",
        help="Python interpreter for pipeline subprocesses (default: .venv/bin/python)",
    )

    subparsers.add_parser("stop", help="Stop the background scheduler")
    subparsers.add_parser("status", help="Show scheduler status and upcoming runs")
    subparsers.add_parser("list", help="List configured ingestion jobs")

    run_now = subparsers.add_parser("run-now", help="Run one pipeline immediately")
    run_now.add_argument(
        "target",
        help="Job id or graph name (e.g. cams, cams-weather, cams_air_quality)",
    )

    return parser


def _cmd_list() -> int:
    now = datetime.now(UTC)
    for job in INGESTION_JOBS:
        nxt = next_run(job.schedule, after=now)
        print(
            f"{job.job_id:10} {job.schedule:16} {job.graph:18} next={nxt.isoformat()}  {job.description}",
        )
    for job in GDPR_JOBS:
        nxt = next_run(job.schedule, after=now)
        print(
            f"{job.job_id:10} {job.schedule:16} {'gdpr-retention':18} next={nxt.isoformat()}  {job.description}",
        )
    return 0


def _cmd_status() -> int:
    payload = scheduler_status()
    print(json.dumps(payload, indent=2))
    return 0


def _cmd_run_now(target: str) -> int:
    job = get_job(target)
    gdpr_job = get_gdpr_job(target)
    if job is None and gdpr_job is None:
        print(f"Unknown job or graph: {target}", file=sys.stderr)
        print("Use `python -m cron list` to see options.", file=sys.stderr)
        return 1

    paths = resolve_runtime()
    scheduler = IngestionScheduler(paths)
    if gdpr_job is not None:
        return scheduler.run_gdpr_once(gdpr_job)
    return scheduler.run_once(job)  # type: ignore[arg-type]


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        validate_schedules()
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    try:
        if args.command == "start":
            start_scheduler(foreground=args.foreground, python=args.python)
            return 0
        if args.command == "stop":
            stop_scheduler()
            print("Scheduler stopped")
            return 0
        if args.command == "status":
            return _cmd_status()
        if args.command == "list":
            return _cmd_list()
        if args.command == "run-now":
            return _cmd_run_now(args.target)
    except SchedulerError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
