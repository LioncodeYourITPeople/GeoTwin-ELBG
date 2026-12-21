"""One-at-a-time (OAT) sensitivity analysis."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from ml.sensitivity.problem import SensitivityProblem, normalize_output_metric
from ml.sensitivity.types import OATEvaluator, SensitivityOutput


@dataclass(frozen=True, slots=True)
class OATCurve:
    """Output curve for a single parameter sweep."""

    parameter: str
    label: str
    values: list[float]
    outputs: list[float]
    impact_outputs: list[dict[str, Any]]
    pm25_pct_samples: list[tuple[float, ...] | None] | None = None
    pm25_abs_samples: list[tuple[float, ...] | None] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class OATResult:
    """Results from one-at-a-time sensitivity sweeps."""

    curves: tuple[OATCurve, ...]
    output_metric: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_metric": self.output_metric,
            "curves": [curve.to_dict() for curve in self.curves],
        }


def _impact_to_dict(output: SensitivityOutput) -> dict[str, Any]:
    return {
        "delta_pm25": output.delta_pm25,
        "delta_no2": output.delta_no2,
        "delta_pm25_pct": output.delta_pm25_pct,
        "delta_no2_pct": output.delta_no2_pct,
        "delta_pm10": output.delta_pm10,
        "delta_o3": output.delta_o3,
        "delta_pm10_pct": output.delta_pm10_pct,
        "delta_o3_pct": output.delta_o3_pct,
    }


def run_oat(
    evaluator: OATEvaluator,
    problem: SensitivityProblem,
    *,
    steps: int = 11,
) -> OATResult:
    """Sweep each parameter independently while others stay at baseline."""
    if steps < 2:
        raise ValueError("steps must be at least 2")

    output_metric = normalize_output_metric(problem.output_metric)
    baseline_values = {
        param.name: param.baseline_value for param in problem.parameters
    }
    curves: list[OATCurve] = []

    for param in problem.parameters:
        values = np.linspace(param.bounds[0], param.bounds[1], steps)
        outputs: list[float] = []
        impact_outputs: list[dict[str, Any]] = []
        pct_samples_per_value: list[tuple[float, ...] | None] = []
        abs_samples_per_value: list[tuple[float, ...] | None] = []

        for value in values:
            param_values = dict(baseline_values)
            param_values[param.name] = float(value)
            impact = evaluator.evaluate(param_values)
            impact_outputs.append(_impact_to_dict(impact))
            outputs.append(impact.metric_value(output_metric))
            pct_samples_per_value.append(impact.pm25_pct_samples)
            abs_samples_per_value.append(impact.pm25_abs_samples)

        curves.append(
            OATCurve(
                parameter=param.name,
                label=param.label,
                values=[float(value) for value in values],
                outputs=outputs,
                impact_outputs=impact_outputs,
                pm25_pct_samples=pct_samples_per_value,
                pm25_abs_samples=abs_samples_per_value,
            ),
        )

    return OATResult(curves=tuple(curves), output_metric=output_metric)
