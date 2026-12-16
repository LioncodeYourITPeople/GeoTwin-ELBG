"""Quantify policy impact at reference parameter values."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from ml.sensitivity.intervals import ImpactInterval, compute_impact_intervals
from ml.sensitivity.oat import OATCurve, OATResult
from ml.sensitivity.problem import SensitivityParameter, SensitivityProblem
from ml.sensitivity.types import SobolResult


@dataclass(frozen=True, slots=True)
class QuantifiedImpact:
    """Human-readable impact estimate for a policy lever."""

    parameter: str
    label: str
    at_value: float
    unit: str
    absolute_delta_pm25: float
    absolute_delta_no2: float
    relative_delta_pm25_pct: float | None
    relative_delta_no2_pct: float | None
    elasticity: float | None
    absolute_delta_pm10: float = 0.0
    absolute_delta_o3: float = 0.0
    relative_delta_pm10_pct: float | None = None
    relative_delta_o3_pct: float | None = None
    importance_share_pct: float | None = None
    impact_intervals: tuple[ImpactInterval, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _paired_interp(
    at_value: float,
    values: np.ndarray,
    y_values: list[float | None],
) -> float | None:
    """Interpolate using only finite y points paired with their x values."""
    xs: list[float] = []
    ys: list[float] = []
    for x, y in zip(values.tolist(), y_values, strict=True):
        if y is None:
            continue
        try:
            y_f = float(y)
        except (TypeError, ValueError):
            continue
        if not np.isfinite(y_f):
            continue
        xs.append(float(x))
        ys.append(y_f)
    if len(xs) < 2:
        return None
    return float(np.interp(at_value, xs, ys))


def _interpolate_impact(curve: OATCurve, at_value: float) -> dict[str, float | None]:
    values = np.array(curve.values, dtype=float)
    if at_value <= values[0]:
        index = 0
    elif at_value >= values[-1]:
        index = -1
    else:
        result: dict[str, float | None] = {}
        for key in (
            "delta_pm25",
            "delta_no2",
            "delta_pm10",
            "delta_o3",
            "delta_pm25_pct",
            "delta_no2_pct",
            "delta_pm10_pct",
            "delta_o3_pct",
        ):
            if key.endswith("_pct"):
                result[key] = _paired_interp(
                    at_value,
                    values,
                    [item.get(key) for item in curve.impact_outputs],
                )
            else:
                series = [float(item.get(key, 0.0)) for item in curve.impact_outputs]
                result[key] = float(np.interp(at_value, values, series))
        return result

    impact = curve.impact_outputs[index]
    return {
        key: (
            float(impact[key])
            if not key.endswith("_pct") and impact.get(key) is not None
            else impact.get(key)
        )
        for key in (
            "delta_pm25",
            "delta_no2",
            "delta_pm10",
            "delta_o3",
            "delta_pm25_pct",
            "delta_no2_pct",
            "delta_pm10_pct",
            "delta_o3_pct",
        )
    }


def _elasticity(curve: OATCurve, at_value: float, metric_key: str) -> float | None:
    values = np.array(curve.values, dtype=float)
    if len(values) < 2:
        return None

    metric_values = np.array(
        [
            item[metric_key] if item[metric_key] is not None else 0.0
            for item in curve.impact_outputs
        ],
        dtype=float,
    )
    if at_value <= values[0] or at_value >= values[-1]:
        return None

    delta_x = values[1] - values[0]
    if delta_x == 0:
        return None

    metric_at = float(np.interp(at_value, values, metric_values))
    metric_before = float(np.interp(at_value - delta_x, values, metric_values))
    delta_y = metric_at - metric_before
    if metric_before == 0:
        return delta_y / delta_x if delta_x else None
    return (delta_y / metric_before) / (delta_x / at_value) if at_value else None


def _coerce_samples(samples: tuple[float, ...] | list[float] | None) -> tuple[float, ...]:
    if not samples:
        return ()
    return tuple(float(value) for value in samples)


def _samples_at_value(
    curve: OATCurve,
    at_value: float,
    sample_attr: str,
) -> tuple[float, ...] | None:
    """Extract cross-unit samples for the reference parameter value."""
    sample_lists = getattr(curve, sample_attr, None)
    if not sample_lists:
        return None

    values = np.array(curve.values, dtype=float)
    if at_value <= values[0]:
        return _coerce_samples(sample_lists[0]) or None
    if at_value >= values[-1]:
        return _coerce_samples(sample_lists[-1]) or None

    exact_matches = np.flatnonzero(np.isclose(values, at_value))
    if exact_matches.size > 0:
        return _coerce_samples(sample_lists[int(exact_matches[0])]) or None

    upper_idx = int(np.searchsorted(values, at_value))
    lower_idx = upper_idx - 1
    combined = _coerce_samples(sample_lists[lower_idx]) + _coerce_samples(
        sample_lists[upper_idx],
    )
    return combined if len(combined) >= 2 else None


def quantify_oat_impact(
    curve: OATCurve,
    param: SensitivityParameter,
    *,
    at_value: float | None = None,
    importance_share_pct: float | None = None,
) -> QuantifiedImpact:
    """Estimate pollution impact at a reference parameter value."""
    reference = at_value if at_value is not None else param.baseline_value
    impact = _interpolate_impact(curve, reference)
    metric_key = "delta_pm25_pct"
    elasticity = _elasticity(curve, reference, metric_key)

    pct_samples = _samples_at_value(curve, reference, "pm25_pct_samples")
    abs_samples = _samples_at_value(curve, reference, "pm25_abs_samples")

    intervals = compute_impact_intervals(
        pm25_pct_samples=pct_samples,
        pm25_abs_samples=abs_samples,
        point_pm25_pct=impact["delta_pm25_pct"],
        point_pm25_abs=float(impact["delta_pm25"]),
    )

    return QuantifiedImpact(
        parameter=curve.parameter,
        label=param.label,
        at_value=reference,
        unit=param.unit,
        absolute_delta_pm25=float(impact["delta_pm25"]),
        absolute_delta_no2=float(impact["delta_no2"]),
        relative_delta_pm25_pct=impact["delta_pm25_pct"],
        relative_delta_no2_pct=impact["delta_no2_pct"],
        absolute_delta_pm10=float(impact.get("delta_pm10") or 0.0),
        absolute_delta_o3=float(impact.get("delta_o3") or 0.0),
        relative_delta_pm10_pct=impact.get("delta_pm10_pct"),
        relative_delta_o3_pct=impact.get("delta_o3_pct"),
        elasticity=elasticity,
        importance_share_pct=importance_share_pct,
        impact_intervals=tuple(intervals),
    )


def quantify_from_oat(
    oat_result: OATResult,
    problem: SensitivityProblem,
    sobol_result: SobolResult | None = None,
) -> list[QuantifiedImpact]:
    """Quantify impacts for all OAT curves at the problem reference value."""
    importance: dict[str, float] = {}
    if sobol_result is not None:
        total = sum(max(value, 0.0) for value in sobol_result.total_order.values())
        if total > 0:
            for name, value in sobol_result.total_order.items():
                importance[name] = (max(value, 0.0) / total) * 100.0

    param_by_name = {param.name: param for param in problem.parameters}
    impacts: list[QuantifiedImpact] = []
    for curve in oat_result.curves:
        param = param_by_name.get(curve.parameter)
        if param is None:
            continue
        at_value = problem.reference_value
        if param.unit == "%":
            at_value = problem.reference_value
        impacts.append(
            quantify_oat_impact(
                curve,
                param,
                at_value=at_value,
                importance_share_pct=importance.get(curve.parameter),
            ),
        )
    return impacts
