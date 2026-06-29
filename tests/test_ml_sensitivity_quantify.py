"""Tests for sensitivity impact quantification."""

from __future__ import annotations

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
