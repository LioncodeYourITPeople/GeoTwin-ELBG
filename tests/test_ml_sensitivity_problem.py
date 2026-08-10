"""Tests for sensitivity problem definition."""

from __future__ import annotations

from ml.sensitivity.problem import (
    default_sensitivity_problem,
    interventions_from_values,
    problem_from_specs,
)


def test_default_sensitivity_problem_has_three_levers() -> None:
    problem = default_sensitivity_problem()
    assert len(problem.parameters) == 3
    names = {param.name for param in problem.parameters}
    assert "traffic_reduction.percent" in names
    assert "greening.percent" in names
    assert "industrial_reduction.percent" in names


def test_problem_from_specs_custom_bounds() -> None:
    problem = problem_from_specs(
        [
            {
                "intervention_type": "traffic_reduction",
                "param_key": "percent",
                "bounds": [0.0, 50.0],
            },
        ],
    )
    assert len(problem.parameters) == 1
    assert problem.parameters[0].bounds == (0.0, 50.0)


def test_interventions_from_values_skips_baseline() -> None:
    problem = default_sensitivity_problem()
    interventions = interventions_from_values(
        problem,
        {
            "traffic_reduction.percent": 20.0,
            "greening.percent": 0.0,
            "industrial_reduction.percent": 0.0,
        },
    )
    assert len(interventions) == 1
    assert interventions[0].type == "traffic_reduction"
    assert interventions[0].params["percent"] == 20.0


def test_problem_from_specs_rejects_unsupported_levers() -> None:
    try:
        problem_from_specs(
            [
                {
                    "intervention_type": "column_scale",
                    "param_key": "factor",
                },
            ],
        )
    except ValueError as exc:
        assert "Unsupported sensitivity parameter" in str(exc)
    else:
        raise AssertionError("expected ValueError for column_scale.factor")


def test_output_metric_aliases_normalize_pollutant_ids() -> None:
    from ml.sensitivity.problem import normalize_output_metric
    from ml.sensitivity.types import SensitivityOutput

    assert normalize_output_metric("pm25") == "delta_pm25_pct"
    assert normalize_output_metric("no2") == "delta_no2_pct"
    problem = problem_from_specs([], output_metric="pm25")
    assert problem.output_metric == "delta_pm25_pct"

    impact = SensitivityOutput(
        delta_pm25=-1.0,
        delta_no2=-0.5,
        delta_pm25_pct=-10.0,
        delta_no2_pct=-5.0,
    )
    assert impact.metric_value("pm25") == -10.0
    assert impact.metric_value("delta_pm25") == -1.0


def test_interventions_from_values_merges_same_intervention_params() -> None:
    problem = problem_from_specs(
        [
            {"intervention_type": "greening", "param_key": "percent"},
            {"intervention_type": "greening", "param_key": "ndvi_delta"},
        ],
    )
    interventions = interventions_from_values(
        problem,
        {
            "greening.percent": 20.0,
            "greening.ndvi_delta": 0.1,
        },
    )
    assert len(interventions) == 1
    assert interventions[0].type == "greening"
    assert interventions[0].params == {"percent": 20.0, "ndvi_delta": 0.1}
