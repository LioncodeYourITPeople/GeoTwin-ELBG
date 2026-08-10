"""Tests for one-at-a-time sensitivity analysis."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from ml.sensitivity.types import SensitivityOutput
from ml.sensitivity.oat import run_oat
from ml.sensitivity.problem import default_sensitivity_problem


def _mock_evaluator(problem, response_fn):
    evaluator = MagicMock()
    evaluator.evaluate.side_effect = lambda values: response_fn(values)
    return evaluator


def test_run_oat_sweeps_each_parameter_independently() -> None:
    problem = default_sensitivity_problem()

    def response(values: dict[str, float]) -> SensitivityOutput:
        traffic = values.get("traffic_reduction.percent", 0.0)
        return SensitivityOutput(
            delta_pm25=-traffic * 0.1,
            delta_no2=-traffic * 0.05,
            delta_pm25_pct=-traffic * 0.5,
            delta_no2_pct=-traffic * 0.25,
        )

    evaluator = _mock_evaluator(problem, response)
    result = run_oat(evaluator, problem, steps=5)

    assert len(result.curves) == 3
    traffic_curve = next(
        curve for curve in result.curves if curve.parameter == "traffic_reduction.percent"
    )
    assert traffic_curve.values == [0.0, 25.0, 50.0, 75.0, 100.0]
    assert traffic_curve.outputs == [-0.0, -12.5, -25.0, -37.5, -50.0]
    assert evaluator.evaluate.call_count == 15


def test_run_oat_monotonic_traffic_reduction_improves_pollution() -> None:
    problem = default_sensitivity_problem()

    def response(values: dict[str, float]) -> SensitivityOutput:
        traffic = values.get("traffic_reduction.percent", 0.0)
        return SensitivityOutput(
            delta_pm25=-0.2 * traffic,
            delta_no2=-0.1 * traffic,
            delta_pm25_pct=-0.8 * traffic,
            delta_no2_pct=-0.4 * traffic,
        )

    evaluator = _mock_evaluator(problem, response)
    result = run_oat(evaluator, problem, steps=6)
    traffic_curve = next(
        curve for curve in result.curves if curve.parameter == "traffic_reduction.percent"
    )
    outputs = np.array(traffic_curve.outputs)
    assert np.all(np.diff(outputs) < 0)


def test_run_oat_accepts_pm25_output_metric_alias() -> None:
    problem = default_sensitivity_problem()
    # Simulate a twin-manager / client alias that bypassed factory normalization.
    aliased = type(problem)(
        parameters=problem.parameters,
        output_metric="pm25",  # type: ignore[arg-type]
        reference_value=problem.reference_value,
    )

    def response(values: dict[str, float]) -> SensitivityOutput:
        traffic = values.get("traffic_reduction.percent", 0.0)
        return SensitivityOutput(
            delta_pm25=-traffic * 0.1,
            delta_no2=-traffic * 0.05,
            delta_pm25_pct=-traffic * 0.5,
            delta_no2_pct=-traffic * 0.25,
        )

    result = run_oat(_mock_evaluator(aliased, response), aliased, steps=3)
    assert result.output_metric == "delta_pm25_pct"
    traffic_curve = next(
        curve for curve in result.curves if curve.parameter == "traffic_reduction.percent"
    )
    assert traffic_curve.outputs == [-0.0, -25.0, -50.0]
