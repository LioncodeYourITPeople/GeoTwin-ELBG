"""Tests for sensitivity factor ranking."""

from __future__ import annotations

from ml.sensitivity.oat import OATCurve, OATResult
from ml.sensitivity.problem import SensitivityParameter, SensitivityProblem
from ml.sensitivity.quantify import QuantifiedImpact, quantify_from_oat
from ml.sensitivity.rank import rank_factors
from ml.sensitivity.types import SobolResult


def _oat_with_two_curves() -> OATResult:
    traffic = OATCurve(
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
    )
    greening = OATCurve(
        parameter="greening.percent",
        label="Greening / tree planting (percent)",
        values=[0.0, 100.0],
        outputs=[0.0, -8.0],
        impact_outputs=[
            {
                "delta_pm25": 0.0,
                "delta_no2": 0.0,
                "delta_pm25_pct": 0.0,
                "delta_no2_pct": 0.0,
            },
            {
                "delta_pm25": -3.0,
                "delta_no2": -1.5,
                "delta_pm25_pct": -8.0,
                "delta_no2_pct": -4.0,
            },
        ],
    )
    return OATResult(curves=(traffic, greening), output_metric="delta_pm25_pct")


def _two_param_problem() -> SensitivityProblem:
    return SensitivityProblem(
        parameters=(
            SensitivityParameter(
                name="traffic_reduction.percent",
                intervention_type="traffic_reduction",
                param_key="percent",
                bounds=(0.0, 100.0),
                label="Traffic reduction (percent)",
            ),
            SensitivityParameter(
                name="greening.percent",
                intervention_type="greening",
                param_key="percent",
                bounds=(0.0, 100.0),
                label="Greening / tree planting (percent)",
            ),
        ),
        output_metric="delta_pm25_pct",
        reference_value=20.0,
    )


def test_rank_factors_orders_by_impact_magnitude() -> None:
    problem = _two_param_problem()
    oat_result = _oat_with_two_curves()
    quantified = quantify_from_oat(oat_result, problem)
    rankings = rank_factors(oat_result, quantified, problem, method="oat")

    assert rankings[0].factor_id == "traffic_reduction.percent"
    assert rankings[0].direction == "reduces"
    assert rankings[0].rank == 1
    assert rankings[1].factor_id == "greening.percent"


def test_rank_factors_combined_uses_sobol_importance() -> None:
    problem = _two_param_problem()
    oat_result = _oat_with_two_curves()
    quantified: list[QuantifiedImpact] = [
        QuantifiedImpact(
            parameter="traffic_reduction.percent",
            label="Traffic",
            at_value=20.0,
            unit="%",
            absolute_delta_pm25=-4.0,
            absolute_delta_no2=-2.0,
            relative_delta_pm25_pct=-10.0,
            relative_delta_no2_pct=-5.0,
            elasticity=-0.5,
            importance_share_pct=30.0,
        ),
        QuantifiedImpact(
            parameter="greening.percent",
            label="Greening",
            at_value=20.0,
            unit="%",
            absolute_delta_pm25=-2.0,
            absolute_delta_no2=-1.0,
            relative_delta_pm25_pct=-5.0,
            relative_delta_no2_pct=-2.5,
            elasticity=-0.25,
            importance_share_pct=70.0,
        ),
    ]
    sobol = SobolResult(
        parameters=("traffic_reduction.percent", "greening.percent"),
        labels=("Traffic", "Greening"),
        first_order={
            "traffic_reduction.percent": 0.2,
            "greening.percent": 0.5,
        },
        total_order={
            "traffic_reduction.percent": 0.3,
            "greening.percent": 0.7,
        },
        first_order_conf={
            "traffic_reduction.percent": 0.02,
            "greening.percent": 0.03,
        },
        total_order_conf={
            "traffic_reduction.percent": 0.02,
            "greening.percent": 0.03,
        },
        n_samples=128,
    )
    rankings = rank_factors(
        oat_result,
        quantified,
        problem,
        sobol,
        method="combined",
    )
    assert rankings[0].factor_id == "greening.percent"
