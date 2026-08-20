"""Orchestrate post-training model quality verification."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ml.fairness.config import FairnessConfig
from ml.fairness.orchestrator import run_fairness_assessment
from ml.forest.evaluate import evaluate_random_forest
from ml.ops.models import MODEL_LSTM_FORECAST, MODEL_RANDOM_FOREST_RISK, ModelStage
from ml.ops.promotion import PromotionError, promote_model_version
from ml.ops.registry import list_model_versions
from ml.prediction.backtest import evaluate_lstm
from ml.prediction.config import DatasetPaths
from ml.quality.config import SUPPORTED_MODELS, VerifyModelConfig, is_tabular_classifier
from ml.quality.gates import (
    GateResult,
    VerificationError,
    all_gates_passed,
    collect_gate_results,
    failed_gates,
)
from ml.quality.report import build_quality_report, write_quality_report
from ml.validation import ValidationConfig, run_eea_validation

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class VerificationResult:
    passed: bool
    report_path: Path
    report: dict[str, Any]
    gate_results: tuple[GateResult, ...]
    promotion: dict[str, Any]


def _load_metrics(config: VerifyModelConfig, model_dir: Path) -> dict[str, Any]:
    if config.model_name == MODEL_LSTM_FORECAST:
        metrics_path = model_dir / "training_meta.json"
        if not metrics_path.is_file():
            raise FileNotFoundError(f"Missing metrics artifact: {metrics_path}")
        return json.loads(metrics_path.read_text(encoding="utf-8"))

    metrics_path = model_dir / "metrics.json"
    if not metrics_path.is_file():
        raise FileNotFoundError(f"Missing metrics artifact: {metrics_path}")
    return json.loads(metrics_path.read_text(encoding="utf-8"))


def _run_evaluation(config: VerifyModelConfig, model_dir: Path) -> dict[str, Any]:
    if config.model_name == MODEL_RANDOM_FOREST_RISK:
        return evaluate_random_forest(model_dir, config.resolve_dataset_dir())
    if config.model_name == MODEL_LSTM_FORECAST:
        return evaluate_lstm(DatasetPaths.from_dir(config.resolve_dataset_dir()), model_dir)
    raise ValueError(f"Unsupported model for evaluation: {config.model_name}")


def _run_fairness(config: VerifyModelConfig, run_output_dir: Path) -> dict[str, Any]:
    fairness_output = run_output_dir / "fairness"
    fairness_config = FairnessConfig(
        dataset_dir=config.resolve_dataset_dir(),
        model_dir=config.resolve_model_dir(),
        output_dir=fairness_output,
        fail_on_flags=True,
    )
    result = run_fairness_assessment(fairness_config, use_fixtures=config.use_fixtures)
    return {
        "status": "completed",
        "report_path": str(result.report_path),
        "n_flags": result.n_flags,
        "flags": result.report.get("flags", []),
    }


def _run_eea_validation(
    config: VerifyModelConfig,
    run_output_dir: Path,
) -> dict[str, Any]:
    eea_output = run_output_dir / "eea-validation"
    result = run_eea_validation(
        ValidationConfig(
            output_dir=eea_output,
            use_synthetic_covariates=config.use_fixtures,
        ),
    )
    report = result.report.report
    return {
        "status": "completed",
        "n_pairs": result.report.n_pairs,
        "by_metric": report.get("metrics"),
        "notes": report.get("notes"),
        "report_path": str(result.report.report_path),
    }


def _resolve_promote_version(config: VerifyModelConfig) -> int:
    if config.promote_version is not None:
        return config.promote_version
    versions = list_model_versions(config.model_name, settings=config.settings)
    if not versions:
        raise PromotionError(
            f"No registered versions for {config.model_name}; "
            "train with MLOps enabled or pass --version",
        )
    return max(record.version for record in versions)


def _attempt_promotion(
    config: VerifyModelConfig,
    *,
    passed: bool,
) -> dict[str, Any]:
    if not config.promote_on_pass:
        return {"attempted": False}
    if not passed:
        return {
            "attempted": True,
            "succeeded": False,
            "detail": "Verification did not pass; promotion skipped",
        }
    try:
        version = _resolve_promote_version(config)
        result = promote_model_version(
            config.model_name,
            version,
            ModelStage.PRODUCTION,
            settings=config.settings,
        )
    except PromotionError as exc:
        return {
            "attempted": True,
            "succeeded": False,
            "detail": str(exc),
        }
    return {
        "attempted": True,
        "succeeded": True,
        "version": result.version,
        "stage": str(result.stage),
        "canonical_dir": result.canonical_dir,
    }


def run_model_verification(config: VerifyModelConfig) -> VerificationResult:
    """Run quality checks, write a unified report, and optionally promote."""
    if config.model_name not in SUPPORTED_MODELS:
        raise ValueError(
            f"Unsupported model {config.model_name!r}; "
            f"expected one of: {', '.join(sorted(SUPPORTED_MODELS))}",
        )

    model_dir = config.resolve_model_dir()
    timestamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    run_output_dir = config.resolve_output_dir() / f"{config.model_name}-{timestamp}"

    metrics = _load_metrics(config, model_dir)
    evaluation = _run_evaluation(config, model_dir)
    gate_results = collect_gate_results(
        config.model_name,
        model_dir,
        metrics,
        evaluation,
        fail_on_warnings=config.effective_fail_on_warnings(),
        settings=config.settings,
    )

    flags: list[str] = []
    limitations = [
        "Health-risk labels are WHO/EU-inspired pollutant rules, not clinical outcomes.",
        "LSTM forecasts neighbourhood-scale air quality, not observed health events.",
    ]
    fairness_block: dict[str, Any] = {}
    eea_block: dict[str, Any] = {}

    if config.skip_fairness:
        fairness_block = {"status": "skipped", "reason": "skipped via --skip-fairness"}
    elif is_tabular_classifier(config.model_name):
        try:
            fairness_block = _run_fairness(config, run_output_dir)
            if fairness_block.get("flags"):
                flags.extend(fairness_block["flags"])
                gate_results = (*gate_results, GateResult(
                    name="fairness_flags",
                    passed=False,
                    detail=f"{len(fairness_block['flags'])} fairness flag(s) raised",
                    value=len(fairness_block["flags"]),
                ))
        except Exception as exc:
            fairness_block = {"status": "failed", "error": str(exc)}
            gate_results = (*gate_results, GateResult(
                name="fairness_assessment",
                passed=False,
                detail=str(exc),
            ))
    else:
        fairness_block = {
            "status": "skipped",
            "reason": "fairness assessment applies to tabular health-risk classifiers only",
        }

    if config.skip_stations:
        eea_block = {"status": "skipped", "reason": "skipped via --skip-eea"}
    else:
        try:
            eea_block = _run_eea_validation(config, run_output_dir)
        except Exception as exc:
            eea_block = {"status": "failed", "error": str(exc)}
            gate_results = (*gate_results, GateResult(
                name="eea_validation",
                passed=False,
                detail=str(exc),
            ))

    passed = all_gates_passed(gate_results)
    promotion_block = _attempt_promotion(config, passed=passed)
    if promotion_block.get("attempted") and not promotion_block.get("succeeded"):
        passed = False
        gate_results = (*gate_results, GateResult(
            name="promotion",
            passed=False,
            detail=str(promotion_block.get("detail", "promotion failed")),
        ))

    report = build_quality_report(
        model_name=config.model_name,
        model_dir=model_dir,
        passed=passed,
        gate_results=gate_results,
        metrics=metrics,
        evaluation=evaluation,
        fairness=fairness_block,
        eea_validation=eea_block,
        promotion=promotion_block,
        flags=flags,
        limitations=limitations,
    )
    report_path = write_quality_report(report, run_output_dir)

    if not passed:
        failures = failed_gates(gate_results)
        messages = "; ".join(result.detail for result in failures)
        raise VerificationError(
            f"Model verification failed ({len(failures)} gate(s)): {messages}",
            gate_results=gate_results,
            report_path=report_path,
        )

    logger.info("Model verification passed for %s", config.model_name)
    return VerificationResult(
        passed=True,
        report_path=report_path,
        report=report,
        gate_results=gate_results,
        promotion=promotion_block,
    )
