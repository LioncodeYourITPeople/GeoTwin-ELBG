"""Shared sensitivity analysis types."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Protocol

import numpy as np

from ml.sensitivity.problem import OutputMetric, normalize_output_metric

NEGLIGIBLE_PM25_PCT = 0.05
NEGLIGIBLE_PM25_ABS = 0.01


@dataclass(frozen=True, slots=True)
class SensitivityOutput:
    """Aggregated impact metrics from a single parameter evaluation."""

    delta_pm25: float
    delta_no2: float
    delta_pm25_pct: float | None
    delta_no2_pct: float | None
    delta_pm10: float = 0.0
    delta_o3: float = 0.0
    delta_pm10_pct: float | None = None
    delta_o3_pct: float | None = None
    pm25_pct_samples: tuple[float, ...] | None = None
    pm25_abs_samples: tuple[float, ...] | None = None

    def metric_value(self, metric: OutputMetric | str) -> float:
        resolved = normalize_output_metric(str(metric))
        value = getattr(self, resolved)
        if value is None:
            return 0.0
        return float(value)


@dataclass(frozen=True, slots=True)
class SobolResult:
    """Sobol first- and total-order sensitivity indices."""

    parameters: tuple[str, ...]
    labels: tuple[str, ...]
    first_order: dict[str, float]
    total_order: dict[str, float]
    first_order_conf: dict[str, float]
    total_order_conf: dict[str, float]
    n_samples: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class OATEvaluator(Protocol):
    def evaluate(self, param_values: dict[str, float]) -> SensitivityOutput: ...


class BatchEvaluator(Protocol):
    def evaluate_batch(self, samples: np.ndarray) -> np.ndarray: ...
