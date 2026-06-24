"""CLI entry point for the GeoTwin ML package."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

from ml.data.builder import DatasetBuildError, build_training_dataset
from ml.data.config import DatasetBuildConfig, QualityGates, default_date_range
from ml.random_forest.train import TrainConfig, TrainError, train_random_forest


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _build_dataset_command(args: argparse.Namespace) -> int:
    start = _parse_datetime(args.start) if args.start else default_date_range()[0]
    end = _parse_datetime(args.end) if args.end else default_date_range()[1]

    quality_gates = QualityGates.strict() if args.strict else QualityGates()

    config = DatasetBuildConfig(
        start=start,
        end=end,
        output_dir=Path(args.output),
        pilot_cases=tuple(args.pilot_case),
        freq=args.freq,
        cache_dir=Path(args.cache_dir),
        drop_rows_without_weather=args.drop_rows_without_weather,
        quality_gates=quality_gates,
        garage_list_limit=None if args.no_garage_limit else 500,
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


def _train_command(args: argparse.Namespace) -> int:
    config = TrainConfig(
        dataset_dir=Path(args.dataset),
        output_dir=Path(args.output),
        n_estimators=args.n_estimators,
        max_depth=args.max_depth,
        random_state=args.random_state,
    )
    try:
        result = train_random_forest(config)
    except (TrainError, FileNotFoundError) as exc:
        logging.error("%s", exc)
        return 1

    print(f"Model trained -> {result.model_path}")
    print(f"Metrics -> {result.metrics_path}")
    for target, mae in result.val_mae.items():
        r2 = result.val_r2.get(target, float("nan"))
        print(f"  val {target}: MAE={mae:.3f}, R2={r2:.3f}")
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
    build.add_argument(
        "--strict",
        action="store_true",
        help="Enforce production quality gates (min rows, weather coverage)",
    )
    build.add_argument(
        "--no-garage-limit",
        action="store_true",
        help="List all Garage sidecar objects (no 500-key cap)",
    )
    build.set_defaults(handler=_build_dataset_command)

    train = subparsers.add_parser(
        "train",
        help="Train Random Forest on an exported dataset directory",
    )
    train.add_argument(
        "--dataset",
        default="data/processed/training",
        help="Directory with train/val/test parquet and manifest",
    )
    train.add_argument(
        "--output",
        default="data/models/random_forest",
        help="Directory for model.joblib and metrics.json",
    )
    train.add_argument("--n-estimators", type=int, default=200)
    train.add_argument("--max-depth", type=int, default=12)
    train.add_argument("--random-state", type=int, default=42)
    train.set_defaults(handler=_train_command)

    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
