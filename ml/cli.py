"""CLI entry point for the GeoTwin ML package."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

from geotwin_paths import (
    downscaling_dir,
    lstm_model_dir,
    random_forest_model_dir,
    training_dataset_dir,
    validation_reports_dir,
)
from ml.data.builder import DatasetBuildError, build_training_dataset
from ml.data.config import DatasetBuildConfig, QualityGates, default_date_range
from ml.data.synthetic import DummyDatasetConfig, build_dummy_dataset
from ml.downscaling import DownscaleConfig, run_downscaling_pipeline
from ml.forest.evaluate import evaluate_random_forest
from ml.forest.score import ScoreConfig, score_random_forest
from ml.forest.train import TrainConfig, TrainError
from ml.ops.pipelines import (
    train_lstm_pipeline,
    train_random_forest_pipeline,
    tune_lstm_pipeline,
)
from ml.prediction.backtest import (
    backtest_lstm,
    evaluate_lstm,
    write_evaluation_report,
)
from ml.prediction.config import LstmConfig, TuneConfig
from ml.prediction.io import resolve_dataset_paths
from ml.inference.config import InferenceConfig
from ml.inference.orchestrator import run_inference_pipeline
from ml.sensitivity.orchestrator import run_sensitivity_study, sensitivity_config
from ml.sensitivity.problem import problem_from_specs
from ml.whatif.config import WhatIfConfig
from ml.whatif.interventions import Intervention, ScenarioDefinition
from ml.whatif.orchestrator import run_scenario_pipeline
from ml.prediction.train import PredictionTrainError
from ml.governance.seed import seed_demo_proposals_sync
from ml.governance.seed_alerts import seed_demo_alerts_sync
from ml.validation import ValidationConfig, run_eea_validation

_DEFAULT_TRAINING_DIR = str(training_dataset_dir())
_DEFAULT_LSTM_MODEL_DIR = str(lstm_model_dir())
_DEFAULT_RF_MODEL_DIR = str(random_forest_model_dir())
_DEFAULT_DOWNSCALING_DIR = str(downscaling_dir())
_DEFAULT_VALIDATION_DIR = str(validation_reports_dir())


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _build_dummy_dataset_command(args: argparse.Namespace) -> int:
    config = DummyDatasetConfig(
        output_dir=Path(args.output),
        pilot_cases=tuple(args.pilot_case),
        history_days=args.history_days,
        freq=args.freq,
        seed=args.seed,
    )
    try:
        result = build_dummy_dataset(config, seed_db=args.seed_db)
    except (DatasetBuildError, ValueError) as exc:
        logging.error("%s", exc)
        return 1

    print(
        f"Dummy dataset: train={result.train_rows} val={result.val_rows} "
        f"test={result.test_rows} -> {result.output_dir}",
    )
    for warning in result.warnings:
        logging.warning("%s", warning)
    return 0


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
        quality_gates=QualityGates.strict() if args.strict else QualityGates(),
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
        pipeline = train_lstm_pipeline(paths, config, output_dir=output_dir)
    except PredictionTrainError as exc:
        logging.error("%s", exc)
        return 1

    result = pipeline.train_result
    print(
        f"LSTM trained: epochs={result.epochs_run}, "
        f"best_val_rmse={result.best_val_rmse:.4f} -> {result.best_checkpoint}",
    )
    print(f"MLOps run_id={pipeline.run_id}, model_version={pipeline.model_version}")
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
        pipeline = tune_lstm_pipeline(
            paths,
            base_config,
            tune_config,
            output_dir=output_dir,
        )
    except PredictionTrainError as exc:
        logging.error("%s", exc)
        return 1

    tuning_results = pipeline.tuning_results
    print(
        f"Tuning complete: best_val_rmse={tuning_results.get('best_val_rmse')}, "
        f"checkpoint={tuning_results.get('final_checkpoint')}",
    )
    print(f"MLOps run_id={pipeline.run_id}, model_version={pipeline.model_version}")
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


def _train_rf_command(args: argparse.Namespace) -> int:
    dataset_dir = Path(args.dataset_dir)
    output_dir = Path(args.output)
    config = TrainConfig(
        dataset_dir=dataset_dir,
        output_dir=output_dir,
        n_estimators=args.n_estimators,
        max_depth=args.max_depth,
        random_state=args.seed,
    )
    try:
        pipeline = train_random_forest_pipeline(config)
    except TrainError as exc:
        logging.error("%s", exc)
        return 1

    result = pipeline.train_result
    val_accuracy = result.val_accuracy
    accuracy_text = f"{val_accuracy:.4f}" if val_accuracy is not None else "n/a"
    print(
        f"Random Forest trained: val_accuracy={accuracy_text} "
        f"-> {result.model_path}",
    )
    print(f"MLOps run_id={pipeline.run_id}, model_version={pipeline.model_version}")
    if result.label_distribution:
        dist = ", ".join(
            f"{name}={count}"
            for name, count in result.label_distribution.items()
        )
        print(f"Training labels: {dist}")
    if result.warnings:
        print("Warnings:")
        for message in result.warnings:
            print(f"  - {message}")
    if result.feature_importance:
        top_features = list(result.feature_importance.items())[:5]
        print("Top features:")
        for name, value in top_features:
            print(f"  - {name}: {value:.4f}")
    return 0


def _evaluate_rf_command(args: argparse.Namespace) -> int:
    model_dir = Path(args.model_dir)
    dataset_dir = Path(args.dataset_dir)
    report = evaluate_random_forest(model_dir, dataset_dir)
    output_path = model_dir / "evaluation_report.json"
    output_path.write_text(
        __import__("json").dumps(report, indent=2),
        encoding="utf-8",
    )
    test_metrics = report.get("splits", {}).get("test", {}).get("metrics", {})
    print(f"Evaluation written -> {output_path}")
    if test_metrics.get("accuracy") is not None:
        print(f"Test accuracy={test_metrics['accuracy']:.4f}")
    return 0


def _score_rf_command(args: argparse.Namespace) -> int:
    model_dir = Path(args.model_dir)
    dataset_dir = Path(args.dataset_dir)
    output_dir = Path(args.output) if args.output else model_dir
    try:
        result = score_random_forest(
            ScoreConfig(
                model_dir=model_dir,
                dataset_dir=dataset_dir,
                output_dir=output_dir,
                split=args.split,
            ),
        )
    except (FileNotFoundError, ValueError) as exc:
        logging.error("%s", exc)
        return 1

    print(
        f"Scored {result.total_rows} rows; high-risk={result.high_risk_rows} "
        f"-> {result.red_zones_path}",
    )
    if result.high_risk_by_pilot:
        print("High-risk by pilot:")
        for pilot, count in sorted(result.high_risk_by_pilot.items()):
            print(f"  - {pilot}: {count}")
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


def _ops_list_runs_command(args: argparse.Namespace) -> int:
    from ml.ops.tracking import list_runs

    runs = list_runs(args.experiment, limit=args.limit)
    if not runs:
        print("No runs found.")
        return 0
    for run in runs:
        print(
            f"{run.id}  {run.experiment_name}  {run.run_name or '-'}  "
            f"{run.status.value}  {run.created_at.isoformat()}",
        )
    return 0


def _ops_list_versions_command(args: argparse.Namespace) -> int:
    from ml.ops.registry import list_model_versions

    versions = list_model_versions(args.model, limit=args.limit)
    if not versions:
        print(f"No versions found for model {args.model!r}.")
        return 0
    for record in versions:
        print(
            f"v{record.version}  stage={record.stage.value}  "
            f"run={record.run_id}  created={record.created_at.isoformat()}",
        )
    return 0


def _ops_promote_command(args: argparse.Namespace) -> int:
    from ml.ops.models import ModelStage
    from ml.ops.promotion import PromotionError, promote_model_version

    try:
        result = promote_model_version(
            args.model,
            args.version,
            ModelStage(args.stage),
            skip_gates=args.skip_gates,
        )
    except PromotionError as exc:
        logging.error("%s", exc)
        return 1

    print(
        f"Promoted {result.model_name} v{result.version} -> {result.stage.value}",
    )
    if result.canonical_dir:
        print(f"Canonical dir synced -> {result.canonical_dir}")
    return 0


def _run_inference_command(args: argparse.Namespace) -> int:
    config = InferenceConfig(
        mode=args.mode,
        publish=args.publish,
        check_alerts=not args.no_alerts,
        lstm_model_dir=Path(args.lstm_model_dir),
        rf_model_dir=Path(args.rf_model_dir),
        dataset_dir=Path(args.dataset_dir),
        pilot_cases=tuple(args.pilot_case),
    )
    try:
        result = run_inference_pipeline(config)
    except Exception as exc:
        logging.error("%s", exc)
        return 1

    run = result.run
    print(
        f"Inference {run.run_id} finished with status={run.status} "
        f"duration_ms={run.metrics.get('duration_ms')}",
    )
    if result.forecast:
        print(f"  forecast points: {len(result.forecast.forecasts)}")
    if result.risk:
        print(f"  risk scores: {len(result.risk.scores)}")
    if result.alerts:
        print(f"  alerts published: {result.alerts.alerts_published}")
    if run.errors:
        for error in run.errors:
            logging.error("%s", error)
        return 1
    return 0 if run.status in {"success", "partial"} else 1


def _parse_interventions(raw_items: list[str]) -> tuple[Intervention, ...]:
    interventions: list[Intervention] = []
    for raw in raw_items:
        payload = json.loads(raw)
        interventions.append(Intervention.from_dict(payload))
    return tuple(interventions)


def _run_scenario_command(args: argparse.Namespace) -> int:
    scenario = ScenarioDefinition(
        name=args.name,
        description=args.description or "",
        interventions=_parse_interventions(args.intervention),
    )
    config = WhatIfConfig(
        scenario=scenario,
        pilot_cases=tuple(args.pilot_case),
        lstm_model_dir=Path(args.lstm_model_dir),
        rf_model_dir=Path(args.rf_model_dir),
        dataset_dir=Path(args.dataset_dir),
    )
    try:
        result = run_scenario_pipeline(config)
    except Exception as exc:
        logging.error("%s", exc)
        return 1

    run = result.run
    print(
        f"Scenario {run.run_id} ({run.scenario_name}) finished with status={run.status} "
        f"duration_ms={run.metrics.get('duration_ms')}",
    )
    print(f"  impacts: {len(result.impacts)}")
    if run.errors:
        for error in run.errors:
            logging.error("%s", error)
        return 1
    return 0 if run.status in {"success", "partial"} else 1


def _parse_sensitivity_params(raw_specs: list[str]) -> list[dict[str, object]]:
    specs: list[dict[str, object]] = []
    for raw in raw_specs:
        parts = raw.split(":")
        name_parts = parts[0].split(".", 1)
        if len(name_parts) != 2:
            raise ValueError(
                f"Invalid param spec {raw!r}; expected intervention.param or "
                "intervention.param:min:max",
            )
        entry: dict[str, object] = {
            "intervention_type": name_parts[0],
            "param_key": name_parts[1],
        }
        if len(parts) >= 3:
            entry["bounds"] = [float(parts[1]), float(parts[2])]
        specs.append(entry)
    return specs


def _sensitivity_study_command(args: argparse.Namespace) -> int:
    try:
        specs = _parse_sensitivity_params(args.param)
    except ValueError as exc:
        logging.error("%s", exc)
        return 1

    problem = problem_from_specs(
        specs,
        output_metric=args.output_metric,  # type: ignore[arg-type]
        reference_value=args.reference_percent,
    )
    config = sensitivity_config(
        problem,
        pilot_cases=tuple(args.pilot_case),
        lstm_model_dir=Path(args.lstm_model_dir),
        rf_model_dir=Path(args.rf_model_dir),
        dataset_dir=Path(args.dataset_dir),
    )
    methods = tuple(args.method)
    try:
        result = run_sensitivity_study(
            config,
            problem,
            name=args.name,
            methods=methods,  # type: ignore[arg-type]
            oat_steps=args.oat_steps,
            sobol_samples=args.sobol_samples,
            ranking_method=args.ranking_method,
        )
    except Exception as exc:
        logging.error("%s", exc)
        return 1

    study = result.study
    print(
        f"Sensitivity study {study.study_id} ({study.name}) "
        f"finished with status={study.status} duration_ms={study.metrics.get('duration_ms')}",
    )
    if result.summary:
        print(f"  headline: {result.summary.headline}")
    print(f"  rankings: {len(result.rankings)}")
    for ranking in result.rankings[:3]:
        pct = ranking.impact_pm25_pct
        pct_label = f"{pct:.1f}%" if pct is not None else "n/a"
        print(f"    #{ranking.rank} {ranking.label}: {pct_label} PM2.5")
    if study.errors:
        for error in study.errors:
            logging.error("%s", error)
        return 1
    return 0 if study.status in {"success", "partial"} else 1


def _seed_proposals_command(args: argparse.Namespace) -> int:
    try:
        result = seed_demo_proposals_sync(fresh=args.fresh)
    except Exception as exc:
        logging.error("Could not seed demo proposals: %s", exc)
        return 1

    created = result.get("created", [])
    skipped = result.get("skipped", [])
    print(f"Created {len(created)} demo proposal(s)")
    for proposal_id in created:
        print(f"  - {proposal_id}")
    if skipped:
        print(f"Skipped {len(skipped)} existing demo source(s) (use --fresh to add more)")
        for source_id in skipped:
            print(f"  - {source_id}")
    if not created and not skipped:
        logging.error("No demo proposals were created")
        return 1
    return 0


def _seed_alerts_command(args: argparse.Namespace) -> int:
    try:
        result = seed_demo_alerts_sync(fresh=args.fresh)
    except Exception as exc:
        logging.error("Could not seed demo alerts: %s", exc)
        return 1

    created = result.get("created", [])
    skipped = result.get("skipped", [])
    proposals_created = result.get("proposals_created", [])
    proposals_skipped = result.get("proposals_skipped", [])
    print(f"Created {len(created)} demo alert(s)")
    for entity_id in created:
        print(f"  - {entity_id}")
    if skipped:
        print(f"Skipped {len(skipped)} existing alert(s) (use --fresh to replace)")
        for entity_id in skipped:
            print(f"  - {entity_id}")
    if proposals_created:
        print(f"Created {len(proposals_created)} linked proposal(s)")
        for proposal_id in proposals_created:
            print(f"  - {proposal_id}")
    if proposals_skipped:
        print(f"Skipped {len(proposals_skipped)} existing proposal source(s)")
        for source_id in proposals_skipped:
            print(f"  - {source_id}")
    if not created and not skipped:
        logging.error("No demo alerts were created")
        return 1
    return 0


def _build_downscaling_command(args: argparse.Namespace) -> int:
    config = DownscaleConfig(
        output_dir=Path(args.output),
        pilot_cases=tuple(args.pilot_case),
        grid_deg=args.grid_deg,
        random_seed=args.seed,
        use_synthetic_covariates=args.synthetic,
    )
    try:
        result = run_downscaling_pipeline(config)
    except Exception as exc:
        logging.error("Downscaling failed: %s", exc)
        return 1
    print(
        f"Downscaling: cells={result.n_cells} training_rows={result.n_training_rows} "
        f"-> {result.output_dir}",
    )
    for pollutant, metrics in result.metrics.items():
        print(
            f"  {pollutant}: residual_rmse={metrics.get('residual_rmse'):.3f} "
            f"n={metrics.get('n')}",
        )
    print(f"  geojson={result.geojson_path.name}")
    return 0


def _verify_model_command(args: argparse.Namespace) -> int:
    from ml.quality.config import SUPPORTED_MODELS, VerifyModelConfig, default_model_dir
    from ml.quality.gates import VerificationError
    from ml.quality.orchestrator import run_model_verification

    model_name = args.model
    if model_name not in SUPPORTED_MODELS:
        logging.error(
            "Unsupported model %r; expected one of: %s",
            model_name,
            ", ".join(sorted(SUPPORTED_MODELS)),
        )
        return 1

    model_dir = Path(args.model_dir) if args.model_dir else default_model_dir(model_name)
    config = VerifyModelConfig(
        model_name=model_name,
        model_dir=model_dir,
        dataset_dir=Path(args.dataset_dir) if args.dataset_dir else None,
        output_dir=Path(args.output) if args.output else None,
        use_fixtures=bool(args.fixtures),
        fail_on_warnings=bool(args.fail_on_warnings),
        promote_on_pass=bool(args.promote_on_pass),
        promote_version=args.version,
        skip_fairness=bool(args.skip_fairness),
        skip_stations=bool(args.skip_eea),
    )
    try:
        result = run_model_verification(config)
    except VerificationError as exc:
        logging.error("Model verification failed: %s", exc)
        for gate in exc.gate_results:
            if not gate.passed:
                logging.error("  gate %s: %s", gate.name, gate.detail)
        if exc.report_path is not None:
            print(json.dumps({"passed": False, "report_path": str(exc.report_path)}, indent=2))
        return 1
    except Exception as exc:
        logging.error("Model verification failed: %s", exc)
        return 1

    print(
        json.dumps(
            {
                "passed": result.passed,
                "model_name": config.model_name,
                "model_dir": str(model_dir),
                "report_path": str(result.report_path),
                "promotion": result.promotion,
                "gates": [gate.as_dict() for gate in result.gate_results],
            },
            indent=2,
            default=str,
        ),
    )
    return 0


def _assess_fairness_command(args: argparse.Namespace) -> int:
    from ml.fairness.config import FairnessConfig
    from ml.fairness.orchestrator import run_fairness_assessment

    facility_paths: list[Path] = [Path(p) for p in (args.facility_geojson or [])]
    config = FairnessConfig(
        dataset_dir=Path(args.dataset_dir),
        model_dir=Path(args.model_dir),
        output_dir=Path(args.output),
        pilot_cases=tuple(args.pilot_case),
        fail_on_flags=args.fail_on_flags,
        facility_geojson_paths=tuple(facility_paths),
    )
    try:
        result = run_fairness_assessment(config, use_fixtures=bool(args.fixtures))
    except Exception as exc:
        logging.error("Fairness assessment failed: %s", exc)
        return 1
    flags = result.report.get("flags", [])
    print(
        f"Fairness report: flags={result.n_flags} "
        f"-> {result.report_path}",
    )
    for flag in flags:
        print(f"  FLAG: {flag}")
    return 0


def _validate_eea_command(args: argparse.Namespace) -> int:
    config = ValidationConfig(
        downscaling_dir=Path(args.downscaling_dir),
        output_dir=Path(args.output),
        max_pair_distance_km=args.max_distance_km,
        use_synthetic_covariates=args.synthetic,
    )
    try:
        result = run_eea_validation(config, rebuild_downscaling=args.rebuild)
    except Exception as exc:
        logging.error("EEA validation failed: %s", exc)
        return 1
    report = result.report.report
    metrics = report.get("metrics", {}).get("overall", {})
    down = metrics.get("downscaled") or {}
    cams = metrics.get("cams_baseline") or {}
    print(
        f"EEA validation: pairs={result.report.n_pairs} "
        f"downscaled_rmse={down.get('rmse')} cams_rmse={cams.get('rmse')} "
        f"-> {result.report.report_path}",
    )
    improvement = report.get("metrics", {}).get("improvement_vs_cams") or {}
    if improvement:
        print(
            f"  RMSE reduction vs CAMS: {improvement.get('rmse_reduction'):.3f} "
            f"({improvement.get('rmse_reduction_pct'):.1f}%)",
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
        help="Unused legacy option (kept for CLI compatibility)",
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
        help="Enforce production quality gates (min rows, weather coverage, covariates)",
    )
    build.add_argument(
        "--no-garage-limit",
        action="store_true",
        help="Do not truncate Garage object listings (use full history)",
    )
    build.set_defaults(handler=_build_dataset_command)

    build_dummy = subparsers.add_parser(
        "build-dummy-dataset",
        help="Generate synthetic training dataset (no ingestion required)",
    )
    build_dummy.add_argument(
        "--output",
        default=_DEFAULT_TRAINING_DIR,
        help="Output directory for parquet splits",
    )
    build_dummy.add_argument(
        "--history-days",
        type=int,
        default=120,
        help="Days of synthetic 6-hourly history per pilot case (default: 120)",
    )
    build_dummy.add_argument(
        "--freq",
        default="6h",
        help="Resampling frequency (default: 6h)",
    )
    build_dummy.add_argument(
        "--pilot-case",
        action="append",
        dest="pilot_case",
        help="Pilot case to include (repeatable; default: nestos and sandanski)",
    )
    build_dummy.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducible synthetic series",
    )
    build_dummy.add_argument(
        "--seed-db",
        action="store_true",
        help="Also persist air-quality rows to TimescaleDB (requires DATABASE_URL)",
    )
    build_dummy.set_defaults(
        handler=_build_dummy_dataset_command,
        pilot_case=["nestos", "sandanski"],
    )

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

    train_rf = subparsers.add_parser(
        "train-rf",
        help="Train Random Forest health risk classifier",
    )
    train_rf.add_argument(
        "--dataset-dir",
        default=_DEFAULT_TRAINING_DIR,
        help="Directory with train/val/test parquet and manifest",
    )
    train_rf.add_argument(
        "--output",
        default=_DEFAULT_RF_MODEL_DIR,
        help="Output directory for model.joblib and metrics.json",
    )
    train_rf.add_argument("--n-estimators", type=int, default=200)
    train_rf.add_argument("--max-depth", type=int, default=12)
    train_rf.add_argument("--seed", type=int, default=42)
    train_rf.set_defaults(handler=_train_rf_command)

    train_alias = subparsers.add_parser(
        "train",
        help="Alias for train-rf",
    )
    train_alias.add_argument(
        "--dataset-dir",
        default=_DEFAULT_TRAINING_DIR,
        help="Directory with train/val/test parquet and manifest",
    )
    train_alias.add_argument(
        "--output",
        default=_DEFAULT_RF_MODEL_DIR,
        help="Output directory for model.joblib and metrics.json",
    )
    train_alias.add_argument("--n-estimators", type=int, default=200)
    train_alias.add_argument("--max-depth", type=int, default=12)
    train_alias.add_argument("--seed", type=int, default=42)
    train_alias.set_defaults(handler=_train_rf_command)

    evaluate_rf = subparsers.add_parser(
        "evaluate-rf",
        help="Evaluate Random Forest classifier on train/val/test splits",
    )
    evaluate_rf.add_argument(
        "--dataset-dir",
        default=_DEFAULT_TRAINING_DIR,
        help="Directory with train/val/test parquet and manifest",
    )
    evaluate_rf.add_argument(
        "--model-dir",
        default=_DEFAULT_RF_MODEL_DIR,
        help="Directory containing model.joblib",
    )
    evaluate_rf.set_defaults(handler=_evaluate_rf_command)

    score_rf = subparsers.add_parser(
        "score-rf",
        help="Score risk levels and export red_zones.geojson",
    )
    score_rf.add_argument(
        "--dataset-dir",
        default=_DEFAULT_TRAINING_DIR,
        help="Directory with train/val/test parquet and manifest",
    )
    score_rf.add_argument(
        "--model-dir",
        default=_DEFAULT_RF_MODEL_DIR,
        help="Directory containing model.joblib",
    )
    score_rf.add_argument(
        "--output",
        default=None,
        help="Output directory for risk_scores.parquet and red_zones.geojson",
    )
    score_rf.add_argument(
        "--split",
        choices=("train", "val", "test"),
        default="test",
        help="Dataset split to score",
    )
    score_rf.set_defaults(handler=_score_rf_command)

    run_inference = subparsers.add_parser(
        "run-inference",
        help="Run production ML inference (LSTM forecast and/or RF risk scoring)",
    )
    run_inference.add_argument(
        "--mode",
        choices=("full", "lstm", "rf"),
        default="full",
        help="Inference mode (default: full)",
    )
    run_inference.add_argument(
        "--publish",
        action="store_true",
        help="Publish results to Scorpio and TimescaleDB",
    )
    run_inference.add_argument(
        "--no-alerts",
        action="store_true",
        help="Skip risk threshold alert evaluation",
    )
    run_inference.add_argument(
        "--dataset-dir",
        default=_DEFAULT_TRAINING_DIR,
        help="Directory with train/val/test parquet and manifest",
    )
    run_inference.add_argument(
        "--lstm-model-dir",
        default=_DEFAULT_LSTM_MODEL_DIR,
        help="Directory containing LSTM production bundle",
    )
    run_inference.add_argument(
        "--rf-model-dir",
        default=_DEFAULT_RF_MODEL_DIR,
        help="Directory containing Random Forest model.joblib",
    )
    run_inference.add_argument(
        "--pilot-case",
        action="append",
        dest="pilot_case",
        help="Pilot case to score (repeatable; default: nestos and sandanski)",
    )
    run_inference.set_defaults(
        handler=_run_inference_command,
        pilot_case=["nestos", "sandanski"],
    )

    run_scenario = subparsers.add_parser(
        "run-scenario",
        help="Run a what-if policy scenario simulation",
    )
    run_scenario.add_argument("--name", required=True, help="Scenario name")
    run_scenario.add_argument("--description", default="", help="Scenario description")
    run_scenario.add_argument(
        "--intervention",
        action="append",
        dest="intervention",
        default=[],
        help='JSON intervention spec (repeatable), e.g. \'{"type":"traffic_reduction","params":{"percent":20}}\'',
    )
    run_scenario.add_argument(
        "--dataset-dir",
        default=_DEFAULT_TRAINING_DIR,
        help="Directory with train/val/test parquet and manifest",
    )
    run_scenario.add_argument(
        "--lstm-model-dir",
        default=_DEFAULT_LSTM_MODEL_DIR,
        help="Directory containing LSTM production bundle",
    )
    run_scenario.add_argument(
        "--rf-model-dir",
        default=_DEFAULT_RF_MODEL_DIR,
        help="Directory containing Random Forest model.joblib",
    )
    run_scenario.add_argument(
        "--pilot-case",
        action="append",
        dest="pilot_case",
        help="Pilot case to simulate (repeatable; default: nestos and sandanski)",
    )
    run_scenario.set_defaults(
        handler=_run_scenario_command,
        pilot_case=["nestos", "sandanski"],
    )

    sensitivity_study = subparsers.add_parser(
        "sensitivity-study",
        help="Run policy sensitivity analysis (OAT and/or Sobol)",
    )
    sensitivity_study.add_argument("--name", default="Sensitivity study")
    sensitivity_study.add_argument(
        "--param",
        action="append",
        dest="param",
        default=[],
        help="Parameter spec intervention.param or intervention.param:min:max (repeatable)",
    )
    sensitivity_study.add_argument(
        "--method",
        action="append",
        dest="method",
        default=["oat"],
        choices=["oat", "sobol"],
        help=(
            "Analysis method (repeatable). Default: oat. "
            "Sobol is opt-in (--method sobol); Saltelli cost is N×(D+2) full LSTM+RF evals"
        ),
    )
    sensitivity_study.add_argument("--oat-steps", type=int, default=11)
    sensitivity_study.add_argument(
        "--sobol-samples",
        type=int,
        default=64,
        help="Saltelli base sample size N (evals ≈ N×(D+2); min 64)",
    )
    sensitivity_study.add_argument("--reference-percent", type=float, default=20.0)
    sensitivity_study.add_argument(
        "--output-metric",
        default="delta_pm25_pct",
        choices=[
            "delta_pm25",
            "delta_no2",
            "delta_pm10",
            "delta_o3",
            "delta_pm25_pct",
            "delta_no2_pct",
            "delta_pm10_pct",
            "delta_o3_pct",
        ],
    )
    sensitivity_study.add_argument(
        "--ranking-method",
        default="combined",
        choices=["oat", "sobol", "combined"],
    )
    sensitivity_study.add_argument(
        "--dataset-dir",
        default=_DEFAULT_TRAINING_DIR,
        help="Directory with train/val/test parquet and manifest",
    )
    sensitivity_study.add_argument(
        "--lstm-model-dir",
        default=_DEFAULT_LSTM_MODEL_DIR,
        help="Directory containing LSTM production bundle",
    )
    sensitivity_study.add_argument(
        "--rf-model-dir",
        default=_DEFAULT_RF_MODEL_DIR,
        help="Directory containing Random Forest model.joblib",
    )
    sensitivity_study.add_argument(
        "--pilot-case",
        action="append",
        dest="pilot_case",
        help="Pilot case to simulate (repeatable; default: nestos and sandanski)",
    )
    sensitivity_study.set_defaults(
        handler=_sensitivity_study_command,
        pilot_case=["nestos", "sandanski"],
    )

    ops = subparsers.add_parser("ops", help="MLOps registry commands")
    ops_sub = ops.add_subparsers(dest="ops_command", required=True)

    list_runs = ops_sub.add_parser("list-runs", help="List experiment runs")
    list_runs.add_argument("--experiment", default=None)
    list_runs.add_argument("--limit", type=int, default=100)
    list_runs.set_defaults(handler=_ops_list_runs_command)

    list_versions = ops_sub.add_parser("list-versions", help="List registered model versions")
    list_versions.add_argument("--model", required=True)
    list_versions.add_argument("--limit", type=int, default=100)
    list_versions.set_defaults(handler=_ops_list_versions_command)

    promote = ops_sub.add_parser("promote", help="Promote a model version to staging/production")
    promote.add_argument("--model", required=True)
    promote.add_argument("--version", type=int, required=True)
    promote.add_argument(
        "--stage",
        choices=("staging", "production", "archived", "none"),
        default="production",
    )
    promote.add_argument("--skip-gates", action="store_true")
    promote.set_defaults(handler=_ops_promote_command)

    seed_proposals = subparsers.add_parser(
        "seed-proposals",
        help="Seed demo human-oversight proposals (risk alert, scenario, sensitivity)",
    )
    seed_proposals.add_argument(
        "--fresh",
        action="store_true",
        help="Create new demo proposals with unique source IDs",
    )
    seed_proposals.set_defaults(handler=_seed_proposals_command)

    seed_alerts = subparsers.add_parser(
        "seed-alerts",
        help="Seed demo active risk alerts (historized + linked proposals)",
    )
    seed_alerts.add_argument(
        "--fresh",
        action="store_true",
        help="Replace/insert demo alerts even when recent ones already exist",
    )
    seed_alerts.set_defaults(handler=_seed_alerts_command)

    build_downscaling = subparsers.add_parser(
        "build-downscaling",
        help="Build neighbourhood grid, train residual downscaler, export AQ GeoJSON",
    )
    build_downscaling.add_argument(
        "--output",
        default=_DEFAULT_DOWNSCALING_DIR,
        help="Output directory for downscaling artifacts",
    )
    build_downscaling.add_argument(
        "--pilot-case",
        action="append",
        default=["nestos", "sandanski"],
        help="Pilot case to include (repeatable)",
    )
    build_downscaling.add_argument(
        "--grid-deg",
        type=float,
        default=0.01,
        help="Neighbourhood cell size in degrees (~1 km at 41°N)",
    )
    build_downscaling.add_argument("--seed", type=int, default=42)
    build_downscaling.add_argument(
        "--synthetic",
        action="store_true",
        help="Use synthetic covariates and EEA references (offline / CI)",
    )
    build_downscaling.set_defaults(handler=_build_downscaling_command)

    validate_eea = subparsers.add_parser(
        "validate-eea",
        help="LabGeo-style validation: downscaled/CAMS vs EEA reference stations",
    )
    validate_eea.add_argument(
        "--downscaling-dir",
        default=_DEFAULT_DOWNSCALING_DIR,
        help="Directory with neighbourhood_aq.parquet and EEA reference",
    )
    validate_eea.add_argument(
        "--output",
        default=_DEFAULT_VALIDATION_DIR,
        help="Directory for validation reports",
    )
    validate_eea.add_argument(
        "--max-distance-km",
        type=float,
        default=15.0,
        help="Max station–cell pairing distance",
    )
    validate_eea.add_argument(
        "--rebuild",
        action="store_true",
        help="Rebuild downscaling artifacts before validating",
    )
    validate_eea.add_argument(
        "--synthetic",
        action="store_true",
        help="When rebuilding, use synthetic covariates and EEA references",
    )
    validate_eea.set_defaults(handler=_validate_eea_command)

    assess_fairness = subparsers.add_parser(
        "assess-fairness",
        help="Bias and fairness assessment (geographic, demographic-context, vulnerability coverage)",
    )
    assess_fairness.add_argument(
        "--dataset-dir",
        default=_DEFAULT_TRAINING_DIR,
        help="Directory with train/val/test parquet and manifest",
    )
    assess_fairness.add_argument(
        "--model-dir",
        default=_DEFAULT_RF_MODEL_DIR,
        help="Directory with trained RF model.joblib",
    )
    assess_fairness.add_argument(
        "--output",
        default=".geotwin/ml/fairness-reports",
        help="Output directory for fairness report artifacts",
    )
    assess_fairness.add_argument(
        "--pilot-case",
        action="append",
        default=["nestos", "sandanski"],
        help="Pilot case to include (repeatable)",
    )
    assess_fairness.add_argument(
        "--facility-geojson",
        action="append",
        default=[],
        help="Vulnerable-facility GeoJSON path (repeatable)",
    )
    assess_fairness.add_argument(
        "--fixtures",
        action="store_true",
        help="Use packaged demo facility GeoJSON (offline / CI)",
    )
    assess_fairness.add_argument(
        "--fail-on-flags",
        action="store_true",
        help="Exit non-zero if any disparity flags are raised (CI gating)",
    )
    assess_fairness.set_defaults(handler=_assess_fairness_command)

    verify_model = subparsers.add_parser(
        "verify-model",
        help="Run post-training quality gates, evaluation, fairness, and EEA validation",
    )
    verify_model.add_argument(
        "--model",
        required=True,
        choices=["lstm-forecast", "random-forest-risk"],
        help="Registered model name to verify",
    )
    verify_model.add_argument(
        "--dataset-dir",
        default=None,
        help="Training dataset directory (default canonical path)",
    )
    verify_model.add_argument(
        "--model-dir",
        default=None,
        help="Model artifact directory (default canonical path for --model)",
    )
    verify_model.add_argument(
        "--output",
        default=None,
        help="Quality reports root directory (default .geotwin/ml/quality-reports)",
    )
    verify_model.add_argument(
        "--fixtures",
        action="store_true",
        help="Use synthetic fairness/EEA fixtures (CI-safe)",
    )
    verify_model.add_argument(
        "--fail-on-warnings",
        action="store_true",
        help="Fail when training metrics contain warnings",
    )
    verify_model.add_argument(
        "--promote-on-pass",
        action="store_true",
        help="Promote the model version to production when all gates pass",
    )
    verify_model.add_argument(
        "--version",
        type=int,
        default=None,
        help="Registry version to promote (default: latest)",
    )
    verify_model.add_argument(
        "--skip-fairness",
        action="store_true",
        help="Skip fairness assessment",
    )
    verify_model.add_argument(
        "--skip-eea",
        action="store_true",
        help="Skip EEA station validation",
    )
    verify_model.set_defaults(handler=_verify_model_command)

    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
