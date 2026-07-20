"""Orchestrate production ML inference pipelines."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from broker.config import get_broker_settings
from ml.inference.alerts import AlertResult, check_risk_thresholds
from ml.inference.config import InferenceConfig
from ml.inference.errors import InferenceError, ModelNotFoundError
from ml.inference.features import build_inference_frame
from ml.inference.lstm import LstmForecastResult, run_lstm_forecast
from ml.inference.publish import PublishResult, publish_forecasts, publish_risk_scores
from ml.inference.risk import RiskScoreResult, run_risk_scoring
from ml.inference.runs import InferenceRun, persist_run
from ml.ops.models import MODEL_LSTM_FORECAST, MODEL_RANDOM_FOREST_RISK
from ml.ops.registry import resolve_model_version_label
from ml.ops.tracking import start_run
from catalog.prov import InferenceProvenance

logger = logging.getLogger(__name__)

EXPERIMENT_INFERENCE = "inference"


@dataclass
class InferencePipelineResult:
    run: InferenceRun
    forecast: LstmForecastResult | None = None
    risk: RiskScoreResult | None = None
    forecast_publish: PublishResult | None = None
    risk_publish: PublishResult | None = None
    alerts: AlertResult | None = None
    warnings: list[str] = field(default_factory=list)


def _model_available(model_dir: Path, *, lstm: bool) -> bool:
    model_dir = Path(model_dir)
    if lstm:
        return (model_dir / "model_scripted.pt").is_file()
    return (model_dir / "model.joblib").is_file()


def _resolve_status(result: InferencePipelineResult) -> str:
    errors = list(result.run.errors)
    if result.forecast_publish:
        errors.extend(result.forecast_publish.errors)
    if result.risk_publish:
        errors.extend(result.risk_publish.errors)
    if result.alerts:
        errors.extend(result.alerts.errors)

    has_output = bool(
        (result.forecast and result.forecast.forecasts)
        or (result.risk and result.risk.scores),
    )
    if errors and has_output:
        return "partial"
    if errors or not has_output:
        return "failed"
    return "success"


def run_inference_pipeline(config: InferenceConfig | None = None) -> InferencePipelineResult:
    """Execute the inference pipeline for LSTM forecasts and/or RF risk scoring."""
    cfg = config or InferenceConfig.from_defaults()
    run = InferenceRun.start(cfg.mode)
    result = InferencePipelineResult(run=run)

    logger.info("Starting inference run_id=%s mode=%s", run.run_id, cfg.mode)

    try:
        with start_run(EXPERIMENT_INFERENCE, run_name=run.run_id) as tracking:
            tracking.log_param("mode", cfg.mode)
            tracking.log_param("publish", cfg.publish)

            featured = build_inference_frame(cfg)

            if cfg.mode in ("full", "lstm"):
                if not _model_available(cfg.lstm_model_dir, lstm=True):
                    raise ModelNotFoundError(
                        f"LSTM model not found in {cfg.lstm_model_dir}",
                    )
                result.forecast = run_lstm_forecast(
                    featured,
                    model_dir=cfg.lstm_model_dir,
                    dataset_dir=cfg.dataset_dir,
                    forecast_horizons_hours=cfg.forecast_horizons_hours,
                )
                result.warnings.extend(result.forecast.warnings)
                run.model_versions["lstm"] = resolve_model_version_label(
                    MODEL_LSTM_FORECAST,
                    result.forecast.model_version,
                )
                run.metrics["forecast_points"] = len(result.forecast.forecasts)
                if cfg.publish:
                    lstm_prov = InferenceProvenance.create(
                        run_id=run.run_id,
                        model_name=MODEL_LSTM_FORECAST,
                        model_version=str(run.model_versions["lstm"]),
                    )
                    result.forecast_publish = publish_forecasts(
                        result.forecast,
                        provenance=lstm_prov,
                    )
                    run.metrics["forecast_entities_published"] = (
                        result.forecast_publish.entities_published
                    )

            if cfg.mode in ("full", "rf"):
                if not _model_available(cfg.rf_model_dir, lstm=False):
                    raise ModelNotFoundError(
                        f"RF model not found in {cfg.rf_model_dir}",
                    )
                result.risk = run_risk_scoring(
                    featured,
                    model_dir=cfg.rf_model_dir,
                    dataset_dir=cfg.dataset_dir,
                    risk_config=cfg.risk_config,
                )
                result.warnings.extend(result.risk.warnings)
                metrics_path = cfg.rf_model_dir / "metrics.json"
                if metrics_path.exists():
                    manifest_version = json.loads(
                        metrics_path.read_text(encoding="utf-8"),
                    ).get("model_version", "unknown")
                    run.model_versions["random_forest"] = resolve_model_version_label(
                        MODEL_RANDOM_FOREST_RISK,
                        manifest_version,
                    )
                run.metrics["risk_scores"] = len(result.risk.scores)
                run.metrics["high_risk_pilots"] = len(result.risk.high_risk_pilots)
                if cfg.publish:
                    rf_version = str(
                        run.model_versions.get("random_forest")
                        or "unknown",
                    )
                    rf_prov = InferenceProvenance.create(
                        run_id=run.run_id,
                        model_name=MODEL_RANDOM_FOREST_RISK,
                        model_version=rf_version,
                    )
                    result.risk_publish = publish_risk_scores(
                        result.risk,
                        provenance=rf_prov,
                    )
                    run.metrics["risk_entities_published"] = (
                        result.risk_publish.entities_published
                    )

            if cfg.check_alerts and (result.forecast or result.risk):
                broker_settings = get_broker_settings()
                result.alerts = check_risk_thresholds(
                    forecasts=result.forecast,
                    risk_scores=result.risk,
                    thresholds=cfg.risk_config.thresholds,
                    dedup_hours=cfg.alert_dedup_hours,
                    callback_url=broker_settings.notification_endpoint,
                )
                run.metrics["alerts_triggered"] = result.alerts.alerts_published
                run.metrics["alert_breaches"] = len(result.alerts.breaches)

            tracking.log_metrics(
                {
                    key: float(value)
                    for key, value in run.metrics.items()
                    if isinstance(value, (int, float))
                },
            )

    except Exception as exc:
        logger.exception("Inference pipeline failed: %s", exc)
        run.errors.append(str(exc))
        if not isinstance(exc, InferenceError):
            run.errors.append(type(exc).__name__)

    status = _resolve_status(result)
    run.finish(status)
    persist_run(run)
    logger.info(
        "Inference run_id=%s finished status=%s duration_ms=%s",
        run.run_id,
        run.status,
        run.metrics.get("duration_ms"),
    )
    return result


def inference_status(config: InferenceConfig | None = None) -> dict:
    """Return production model availability and latest run summary."""
    from cron.schedules import INGESTION_JOBS, next_run
    from ml.inference.runs import list_inference_runs

    cfg = config or InferenceConfig.from_defaults()
    latest_runs = list_inference_runs(limit=1)
    latest = latest_runs[0] if latest_runs else None

    cron_jobs = {job.job_id: job for job in INGESTION_JOBS}
    ml_forecast = cron_jobs.get("ml-forecast")
    ml_score = cron_jobs.get("ml-score")

    return {
        "lstm_model_available": _model_available(cfg.lstm_model_dir, lstm=True),
        "rf_model_available": _model_available(cfg.rf_model_dir, lstm=False),
        "lstm_model_dir": str(cfg.lstm_model_dir),
        "rf_model_dir": str(cfg.rf_model_dir),
        "latest_run": latest.to_dict() if latest else None,
        "next_ml_forecast": (
            next_run(ml_forecast.schedule).isoformat() if ml_forecast else None
        ),
        "next_ml_score": next_run(ml_score.schedule).isoformat() if ml_score else None,
    }
