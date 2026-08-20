"""Quality gates for post-training model verification."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ml.ops.config import MlOpsSettings
from ml.ops.models import MODEL_LSTM_FORECAST, MODEL_RANDOM_FOREST_RISK
from ml.quality.config import is_tabular_classifier


class VerificationError(RuntimeError):
    """Raised when one or more verification gates fail."""

    def __init__(
        self,
        message: str,
        *,
        gate_results: tuple["GateResult", ...] = (),
        report_path: Path | None = None,
    ) -> None:
        super().__init__(message)
        self.gate_results = gate_results
        self.report_path = report_path


@dataclass(frozen=True, slots=True)
class GateResult:
    name: str
    passed: bool
    detail: str
    value: float | int | str | None = None
    threshold: float | int | str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "passed": self.passed,
            "detail": self.detail,
            "value": self.value,
            "threshold": self.threshold,
        }


def _f1_metric(metrics: dict[str, Any]) -> float | None:
    weighted = metrics.get("weighted_f1")
    if weighted is not None:
        return float(weighted)
    macro = metrics.get("macro_f1")
    if macro is not None:
        return float(macro)
    return None


def _artifact_present(path: Path, gate_name: str) -> GateResult:
    passed = path.is_file()
    return GateResult(
        name=gate_name,
        passed=passed,
        detail=(f"Found {path.name}" if passed else f"Missing metrics artifact: {path}"),
    )


def check_artifact_gates(model_name: str, model_dir: Path) -> list[GateResult]:
    results: list[GateResult] = []

    if is_tabular_classifier(model_name):
        results.append(_artifact_present(model_dir / "metrics.json", "metrics_artifact"))
        model_path = model_dir / "model.joblib"
        passed = model_path.is_file()
        results.append(
            GateResult(
                name="model_artifact",
                passed=passed,
                detail=(
                    f"Found {model_path.name}"
                    if passed
                    else f"Missing model artifact: {model_path}"
                ),
            ),
        )
    elif model_name == MODEL_LSTM_FORECAST:
        results.append(
            _artifact_present(model_dir / "training_meta.json", "metrics_artifact"),
        )
        model_path = model_dir / "best_model.pt"
        passed = model_path.is_file()
        results.append(
            GateResult(
                name="model_artifact",
                passed=passed,
                detail=(
                    f"Found {model_path.name}"
                    if passed
                    else f"Missing model artifact: {model_path}"
                ),
            ),
        )
    return results


def check_warning_gate(
    metrics: dict[str, Any],
    *,
    fail_on_warnings: bool,
) -> list[GateResult]:
    warnings = metrics.get("warnings") or []
    if not isinstance(warnings, list):
        warnings = [str(warnings)]
    if not warnings:
        return [
            GateResult(
                name="training_warnings",
                passed=True,
                detail="No training warnings",
            ),
        ]
    if fail_on_warnings:
        return [
            GateResult(
                name="training_warnings",
                passed=False,
                detail=f"{len(warnings)} training warning(s): {warnings[0]}",
                value=len(warnings),
            ),
        ]
    return [
        GateResult(
            name="training_warnings",
            passed=True,
            detail=f"{len(warnings)} training warning(s) recorded (informational)",
            value=len(warnings),
        ),
    ]


def check_tabular_gates(
    model_name: str,
    metrics: dict[str, Any],
    evaluation: dict[str, Any],
    settings: MlOpsSettings,
) -> list[GateResult]:
    results: list[GateResult] = []

    if model_name != MODEL_RANDOM_FOREST_RISK:
        return results

    threshold = settings.rf_min_val_accuracy
    val_value = metrics.get("val_accuracy")
    gate_name = "val_accuracy"

    if threshold is not None:
        if val_value is None:
            results.append(
                GateResult(
                    name=gate_name,
                    passed=False,
                    detail=f"Missing {gate_name} in metrics.json",
                    threshold=threshold,
                ),
            )
        else:
            passed = float(val_value) >= float(threshold)
            results.append(
                GateResult(
                    name=gate_name,
                    passed=passed,
                    detail=(
                        f"{gate_name} {float(val_value):.4f} "
                        f"{'≥' if passed else '<'} threshold {float(threshold):.4f}"
                    ),
                    value=float(val_value),
                    threshold=float(threshold),
                ),
            )

    test_metrics = evaluation.get("splits", {}).get("test", {}).get("metrics", {})
    test_f1 = _f1_metric(test_metrics)
    if settings.min_test_f1 is not None:
        if test_f1 is None:
            results.append(
                GateResult(
                    name="test_f1",
                    passed=False,
                    detail="Missing test split F1 in evaluation report",
                    threshold=settings.min_test_f1,
                ),
            )
        else:
            passed = test_f1 >= float(settings.min_test_f1)
            results.append(
                GateResult(
                    name="test_f1",
                    passed=passed,
                    detail=(
                        f"test F1 {test_f1:.4f} "
                        f"{'≥' if passed else '<'} threshold {settings.min_test_f1:.4f}"
                    ),
                    value=test_f1,
                    threshold=float(settings.min_test_f1),
                ),
            )

    train_metrics = evaluation.get("splits", {}).get("train", {}).get("metrics", {})
    train_f1 = _f1_metric(train_metrics)
    if settings.max_train_test_gap is not None and train_f1 is not None and test_f1 is not None:
        gap = train_f1 - test_f1
        passed = gap <= float(settings.max_train_test_gap)
        results.append(
            GateResult(
                name="train_test_gap",
                passed=passed,
                detail=(
                    f"train-test F1 gap {gap:.4f} "
                    f"{'≤' if passed else '>'} max {settings.max_train_test_gap:.4f}"
                ),
                value=gap,
                threshold=float(settings.max_train_test_gap),
            ),
        )

    if settings.min_high_risk_recall is not None:
        recall = (test_metrics.get("recall") or {}).get("high")
        if recall is None:
            results.append(
                GateResult(
                    name="high_risk_recall",
                    passed=False,
                    detail="Missing high-risk recall on test split",
                    threshold=settings.min_high_risk_recall,
                ),
            )
        else:
            passed = float(recall) >= float(settings.min_high_risk_recall)
            results.append(
                GateResult(
                    name="high_risk_recall",
                    passed=passed,
                    detail=(
                        f"high-risk recall {float(recall):.4f} "
                        f"{'≥' if passed else '<'} threshold "
                        f"{settings.min_high_risk_recall:.4f}"
                    ),
                    value=float(recall),
                    threshold=float(settings.min_high_risk_recall),
                ),
            )

    return results


def check_lstm_gates(
    metrics: dict[str, Any],
    settings: MlOpsSettings,
) -> list[GateResult]:
    results: list[GateResult] = []
    val_rmse = metrics.get("best_val_rmse")
    if val_rmse is None:
        results.append(
            GateResult(
                name="val_rmse",
                passed=False,
                detail="Missing best_val_rmse in training_meta.json",
            ),
        )
    else:
        passed = True
        detail = f"best_val_rmse present ({float(val_rmse):.4f})"
        threshold = settings.lstm_max_val_rmse
        if threshold is not None:
            passed = float(val_rmse) <= float(threshold)
            detail = (
                f"best_val_rmse {float(val_rmse):.4f} "
                f"{'≤' if passed else '>'} threshold {float(threshold):.4f}"
            )
        results.append(
            GateResult(
                name="val_rmse",
                passed=passed,
                detail=detail,
                value=float(val_rmse),
                threshold=float(threshold) if threshold is not None else None,
            ),
        )
    return results


def collect_gate_results(
    model_name: str,
    model_dir: Path,
    metrics: dict[str, Any],
    evaluation: dict[str, Any],
    *,
    fail_on_warnings: bool,
    settings: MlOpsSettings,
) -> tuple[GateResult, ...]:
    results: list[GateResult] = []
    results.extend(check_artifact_gates(model_name, model_dir))
    results.extend(check_warning_gate(metrics, fail_on_warnings=fail_on_warnings))
    if is_tabular_classifier(model_name):
        results.extend(check_tabular_gates(model_name, metrics, evaluation, settings))
    elif model_name == MODEL_LSTM_FORECAST:
        results.extend(check_lstm_gates(metrics, settings))
    return tuple(results)


def failed_gates(gate_results: tuple[GateResult, ...]) -> tuple[GateResult, ...]:
    return tuple(result for result in gate_results if not result.passed)


def all_gates_passed(gate_results: tuple[GateResult, ...]) -> bool:
    return not failed_gates(gate_results)
