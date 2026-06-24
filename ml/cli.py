"""CLI entry point for the GeoTwin ML package."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

from geotwin_paths import lstm_model_dir, training_dataset_dir
from ml.data.builder import DatasetBuildError, build_training_dataset
from ml.data.config import DatasetBuildConfig, default_date_range
from ml.prediction.backtest import (
    backtest_lstm,
    evaluate_lstm,
    write_evaluation_report,
)
from ml.prediction.config import LstmConfig, TuneConfig
from ml.prediction.export import export_model_bundle
from ml.prediction.io import resolve_dataset_paths
from ml.prediction.train import PredictionTrainError, train_lstm
from ml.prediction.tune import tune_lstm

_DEFAULT_TRAINING_DIR = str(training_dataset_dir())
_DEFAULT_LSTM_MODEL_DIR = str(lstm_model_dir())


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


def _lstm_config_from_args(args: argparse.Namespace) -> LstmConfig:
    return LstmConfig(
        lookback_steps=args.lookback_steps,
        forecast_steps=args.forecast_steps,
        encoder_layers=args.encoder_layers,
        decoder_layers=args.decoder_layers,
        hidden_units=args.hidden_units,
        learning_rate=args.learning_rate,
        batch_size=args.batch_size,
        max_epochs=args.epochs,
        patience=args.patience,
        seed=args.seed,
    )


def _train_lstm_command(args: argparse.Namespace) -> int:
    paths = resolve_dataset_paths(Path(args.dataset_dir))
    config = _lstm_config_from_args(args)
    output_dir = Path(args.output)

    try:
        result = train_lstm(paths, config, output_dir=output_dir)
    except PredictionTrainError as exc:
        logging.error("%s", exc)
        return 1

    eval_report = evaluate_lstm(paths, output_dir, config)
    export_model_bundle(
        paths,
        output_dir,
        output_dir=output_dir,
        evaluation_report=eval_report,
    )

    print(
        f"LSTM trained: epochs={result.epochs_run}, "
        f"best_val_rmse={result.best_val_rmse:.4f} -> {result.best_checkpoint}",
    )
    if result.warnings:
        print("Warnings:")
        for warning in result.warnings:
            print(f"  - {warning}")
    return 0


def _tune_lstm_command(args: argparse.Namespace) -> int:
    paths = resolve_dataset_paths(Path(args.dataset_dir))
    base_config = _lstm_config_from_args(args)
    tune_config = TuneConfig(
        max_epochs=args.tune_epochs,
        patience=args.tune_patience,
    )
    output_dir = Path(args.output)

    try:
        best_config, tuning_results = tune_lstm(
            paths,
            base_config,
            tune_config,
            output_dir=output_dir,
        )
    except PredictionTrainError as exc:
        logging.error("%s", exc)
        return 1

    eval_report = evaluate_lstm(paths, output_dir, best_config)
    export_model_bundle(
        paths,
        output_dir,
        output_dir=output_dir,
        evaluation_report=eval_report,
    )

    print(
        f"Tuning complete: best_val_rmse={tuning_results.get('best_val_rmse')}, "
        f"checkpoint={tuning_results.get('final_checkpoint')}",
    )
    return 0


def _evaluate_lstm_command(args: argparse.Namespace) -> int:
    model_dir = Path(args.model_dir)
    paths = resolve_dataset_paths(Path(args.dataset_dir))
    report = evaluate_lstm(paths, model_dir)
    output_path = write_evaluation_report(
        report,
        model_dir / "evaluation_report.json",
    )
    test_metrics = report.get("splits", {}).get("test", {}).get("metrics", {})
    overall = test_metrics.get("overall", {})
    print(f"Evaluation written -> {output_path}")
    if overall:
        print(
            f"Test RMSE={overall.get('rmse', 'n/a')}, "
            f"MAE={overall.get('mae', 'n/a')}, "
            f"horizon_mean_rmse={overall.get('eval_horizon_rmse_mean', 'n/a')}",
        )
    return 0


def _backtest_lstm_command(args: argparse.Namespace) -> int:
    model_dir = Path(args.model_dir)
    paths = resolve_dataset_paths(Path(args.dataset_dir))
    report = backtest_lstm(paths, model_dir)
    output_path = write_evaluation_report(
        report,
        model_dir / "backtest_report.json",
    )
    metrics = report.get("metrics", {}).get("overall", {})
    print(f"Backtest written -> {output_path}")
    print(f"Origins={report.get('n_origins', 0)}")
    if metrics:
        print(
            f"RMSE={metrics.get('rmse', 'n/a')}, "
            f"MAE={metrics.get('mae', 'n/a')}, "
            f"horizon_mean_rmse={metrics.get('eval_horizon_rmse_mean', 'n/a')}",
        )
    return 0


def _add_lstm_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--dataset-dir",
        default=_DEFAULT_TRAINING_DIR,
        help="Directory with train/val/test parquet and manifest",
    )
    parser.add_argument("--lookback-steps", type=int, default=24)
    parser.add_argument("--forecast-steps", type=int, default=12)
    parser.add_argument("--encoder-layers", type=int, default=2)
    parser.add_argument("--decoder-layers", type=int, default=2)
    parser.add_argument("--hidden-units", type=int, default=128)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--patience", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)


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
        default=_DEFAULT_TRAINING_DIR,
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

    train = subparsers.add_parser("train-lstm", help="Train encoder-decoder LSTM")
    _add_lstm_common_args(train)
    train.add_argument(
        "--output",
        default=_DEFAULT_LSTM_MODEL_DIR,
        help="Output directory for checkpoints and export bundle",
    )
    train.set_defaults(handler=_train_lstm_command)

    tune = subparsers.add_parser("tune-lstm", help="Hyperparameter search for LSTM")
    _add_lstm_common_args(tune)
    tune.add_argument("--tune-epochs", type=int, default=50)
    tune.add_argument("--tune-patience", type=int, default=8)
    tune.add_argument(
        "--output",
        default=_DEFAULT_LSTM_MODEL_DIR,
        help="Output directory for tuning trials and final model",
    )
    tune.set_defaults(handler=_tune_lstm_command)

    evaluate = subparsers.add_parser("evaluate-lstm", help="Evaluate LSTM on splits")
    evaluate.add_argument(
        "--dataset-dir",
        default=_DEFAULT_TRAINING_DIR,
        help="Directory with train/val/test parquet and manifest",
    )
    evaluate.add_argument(
        "--model-dir",
        default=_DEFAULT_LSTM_MODEL_DIR,
        help="Directory containing best_model.pt",
    )
    evaluate.set_defaults(handler=_evaluate_lstm_command)

    backtest = subparsers.add_parser("backtest-lstm", help="Rolling backtest on test split")
    backtest.add_argument(
        "--dataset-dir",
        default=_DEFAULT_TRAINING_DIR,
        help="Directory with train/val/test parquet and manifest",
    )
    backtest.add_argument(
        "--model-dir",
        default=_DEFAULT_LSTM_MODEL_DIR,
        help="Directory containing best_model.pt",
    )
    backtest.set_defaults(handler=_backtest_lstm_command)

    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
