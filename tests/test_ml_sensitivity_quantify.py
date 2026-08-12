"""Tests for sensitivity impact quantification."""

from __future__ import annotations

import pytest

from ml.sensitivity.oat import OATCurve, OATResult
from ml.sensitivity.problem import default_sensitivity_problem
from ml.sensitivity.quantify import quantify_from_oat, quantify_oat_impact


def _sample_oat_result() -> OATResult:
    curve = OATCurve(
        parameter="traffic_reduction.percent",
        label="Traffic reduction (percent)",
        values=[0.0, 10.0, 20.0, 30.0],
        outputs=[0.0, -5.0, -10.0, -15.0],
        impact_outputs=[
            {
                "delta_pm25": 0.0,
                "delta_no2": 0.0,
                "delta_pm25_pct": 0.0,
                "delta_no2_pct": 0.0,
            },
            {
                "delta_pm25": -2.0,
                "delta_no2": -1.0,
                "delta_pm25_pct": -5.0,
                "delta_no2_pct": -2.5,
            },
            {
                "delta_pm25": -4.0,
                "delta_no2": -2.0,
                "delta_pm25_pct": -10.0,
                "delta_no2_pct": -5.0,
            },
            {
                "delta_pm25": -6.0,
                "delta_no2": -3.0,
                "delta_pm25_pct": -15.0,
                "delta_no2_pct": -7.5,
            },
        ],
    )
    return OATResult(curves=(curve,), output_metric="delta_pm25_pct")


def _sample_oat_result_with_samples() -> OATResult:
    curve = OATCurve(
        parameter="traffic_reduction.percent",
        label="Traffic reduction (percent)",
        values=[0.0, 10.0, 20.0, 30.0],
        outputs=[0.0, -5.0, -10.0, -15.0],
        impact_outputs=[
            {
                "delta_pm25": 0.0,
                "delta_no2": 0.0,
                "delta_pm25_pct": 0.0,
                "delta_no2_pct": 0.0,
            },
            {
                "delta_pm25": -2.0,
                "delta_no2": -1.0,
                "delta_pm25_pct": -5.0,
                "delta_no2_pct": -2.5,
            },
            {
                "delta_pm25": -4.0,
                "delta_no2": -2.0,
                "delta_pm25_pct": -10.0,
                "delta_no2_pct": -5.0,
            },
            {
                "delta_pm25": -6.0,
                "delta_no2": -3.0,
                "delta_pm25_pct": -15.0,
                "delta_no2_pct": -7.5,
            },
        ],
        pm25_pct_samples=[
            (-0.5, 0.3, -0.2),
            (-6.0, -4.2, -5.5),
            (-11.0, -9.5, -10.2, -9.8),
            (-16.0, -14.5, -15.2, -14.8),
        ],
        pm25_abs_samples=[
            (-0.1, 0.1, -0.05),
            (-2.5, -1.8, -2.2),
            (-4.5, -3.8, -4.2, -3.9),
            (-6.5, -5.8, -6.2, -5.9),
        ],
    )
    return OATResult(curves=(curve,), output_metric="delta_pm25_pct")


def test_quantify_oat_impact_at_reference_percent() -> None:
    problem = default_sensitivity_problem()
    oat_result = _sample_oat_result()
    param = next(
        item for item in problem.parameters if item.name == "traffic_reduction.percent"
    )
    curve = oat_result.curves[0]
    impact = quantify_oat_impact(curve, param, at_value=20.0)

    assert impact.relative_delta_pm25_pct == -10.0
    assert impact.absolute_delta_pm25 == -4.0
    assert impact.at_value == 20.0


def test_quantify_from_oat_formats_negative_pollution_change() -> None:
    problem = default_sensitivity_problem()
    oat_result = _sample_oat_result()
    impacts = quantify_from_oat(oat_result, problem)
    traffic = next(
        item for item in impacts if item.parameter == "traffic_reduction.percent"
    )
    assert traffic.relative_delta_pm25_pct == -10.0


def test_quantify_oat_impact_includes_intervals_when_samples_present() -> None:
    problem = default_sensitivity_problem()
    oat_result = _sample_oat_result_with_samples()
    param = next(
        item for item in problem.parameters if item.name == "traffic_reduction.percent"
    )
    curve = oat_result.curves[0]
    impact = quantify_oat_impact(curve, param, at_value=20.0)

    assert len(impact.impact_intervals) == 2
    pct_ci = next(iv for iv in impact.impact_intervals if iv.metric == "delta_pm25_pct")
    assert pct_ci.n_samples == 4
    assert pct_ci.method == "percentile"
    assert pct_ci.point == -10.0
    assert pct_ci.lower <= -10.0
    assert pct_ci.upper >= -10.0


def test_quantify_oat_impact_no_intervals_when_no_samples() -> None:
    problem = default_sensitivity_problem()
    oat_result = _sample_oat_result()
    param = next(
        item for item in problem.parameters if item.name == "traffic_reduction.percent"
    )
    curve = oat_result.curves[0]
    impact = quantify_oat_impact(curve, param, at_value=20.0)

    assert len(impact.impact_intervals) == 0


def test_quantify_oat_impact_combines_bracketing_samples_off_grid() -> None:
    problem = default_sensitivity_problem()
    curve = OATCurve(
        parameter="traffic_reduction.percent",
        label="Traffic reduction (percent)",
        values=[0.0, 100.0],
        outputs=[0.0, -20.0],
        impact_outputs=[
            {
                "delta_pm25": 0.0,
                "delta_no2": 0.0,
                "delta_pm25_pct": 0.0,
                "delta_no2_pct": 0.0,
            },
            {
                "delta_pm25": -8.0,
                "delta_no2": -4.0,
                "delta_pm25_pct": -20.0,
                "delta_no2_pct": -10.0,
            },
        ],
        pm25_pct_samples=[
            (-1.0, 1.0),
            (-18.0, -22.0),
        ],
        pm25_abs_samples=[
            (-0.5, 0.5),
            (-7.0, -9.0),
        ],
    )
    param = next(
        item for item in problem.parameters if item.name == "traffic_reduction.percent"
    )

    impact = quantify_oat_impact(curve, param, at_value=20.0)

    assert len(impact.impact_intervals) == 2
    pct_ci = next(iv for iv in impact.impact_intervals if iv.metric == "delta_pm25_pct")
    assert pct_ci.n_samples == 4
    assert pct_ci.lower <= -4.0
    assert pct_ci.upper >= -4.0


def test_interpolate_sparse_none_pct_keeps_x_alignment() -> None:
    """None pct values must not shift remaining points onto the wrong x-axis."""
    from ml.sensitivity.quantify import _interpolate_impact

    curve = OATCurve(
        parameter="traffic_reduction.percent",
        label="Traffic reduction (percent)",
        values=[0.0, 10.0, 20.0, 30.0],
        outputs=[0.0, -5.0, -10.0, -15.0],
        impact_outputs=[
            {
                "delta_pm25": 0.0,
                "delta_no2": 0.0,
                "delta_pm25_pct": None,
                "delta_no2_pct": None,
            },
            {
                "delta_pm25": -2.0,
                "delta_no2": -1.0,
                "delta_pm25_pct": -5.0,
                "delta_no2_pct": -2.5,
            },
            {
                "delta_pm25": -4.0,
                "delta_no2": -2.0,
                "delta_pm25_pct": None,
                "delta_no2_pct": None,
            },
            {
                "delta_pm25": -6.0,
                "delta_no2": -3.0,
                "delta_pm25_pct": -15.0,
                "delta_no2_pct": -7.5,
            },
        ],
    )
    impact = _interpolate_impact(curve, 20.0)
    # Paired points are (10,-5) and (30,-15); at x=20 → -10, not -15 from skewed axes.
    assert impact["delta_pm25_pct"] == pytest.approx(-10.0)
    assert impact["delta_no2_pct"] == pytest.approx(-5.0)
