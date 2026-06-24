"""CLI entry point for the GeoTwin ML package."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

from ml.data.builder import DatasetBuildError, build_training_dataset
from ml.data.config import DatasetBuildConfig, default_date_range


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _build_dataset_command(args: argparse.Namespace) -> int:
    start = _parse_datetime(args.start) if args.start else default_date_range()[0]
    end = _parse_datetime(args.end) if args.end else default_date_range()[1]

    config = DatasetBuildConfig(
        start=start,
        end=end,
        output_dir=Path(args.output),
        pilot_cases=tuple(args.pilot_case),
        freq=args.freq,
        cache_dir=Path(args.cache_dir),
        drop_rows_without_weather=args.drop_rows_without_weather,
    )

    try:
        result = build_training_dataset(config)
    except DatasetBuildError as exc:
        logging.error("%s", exc)
        return 1

    print(
        f"Dataset built: train={result.train_rows}, val={result.val_rows}, "
        f"test={result.test_rows} -> {result.output_dir}",
    )
    if result.warnings:
        print("Warnings:")
        for warning in result.warnings:
            print(f"  - {warning}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ml", description="GeoTwin ML tools")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build = subparsers.add_parser(
        "build-dataset",
        help="Build unified training dataset from ingested sources",
    )
    build.add_argument("--start", help="ISO start datetime (default: one year ago)")
    build.add_argument("--end", help="ISO end datetime (default: now)")
    build.add_argument(
        "--freq",
        default="6h",
        help="Resampling frequency (default: 6h)",
    )
    build.add_argument(
        "--output",
        default="data/processed/training",
        help="Output directory for parquet splits",
    )
    build.add_argument(
        "--cache-dir",
        default=".cache/ml",
        help="Cache directory for CAMS meteorology downloads",
    )
    build.add_argument(
        "--pilot-case",
        action="append",
        default=["nestos", "sandanski"],
        help="Pilot case to include (repeatable)",
    )
    build.add_argument(
        "--drop-rows-without-weather",
        action="store_true",
        help="Drop rows with missing meteorology columns",
    )
    build.set_defaults(handler=_build_dataset_command)
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
