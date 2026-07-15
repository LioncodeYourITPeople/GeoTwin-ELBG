"""Tests for sensitivity narrative summaries."""

from __future__ import annotations

from ml.sensitivity.narrative import build_summary
from ml.sensitivity.problem import default_sensitivity_problem
from ml.sensitivity.rank import FactorRanking


def _negligible_rankings() -> list[FactorRanking]:
    return [
        FactorRanking(
            rank=1,
            factor_id="traffic_reduction.percent",
            label="Traffic reduction (percent)",
            impact_pm25_pct=0.02,
            impact_pm25_abs=0.001,
            direction="neutral",
            confidence="medium",
            score=0.02,
            importance_share_pct=100.0,
        ),
        FactorRanking(
            rank=2,
            factor_id="greening.percent",
            label="Greening / tree planting (percent)",
            impact_pm25_pct=0.0,
            impact_pm25_abs=0.0,
            direction="neutral",
            confidence="medium",
            score=0.0,
            importance_share_pct=0.0,
        ),
        FactorRanking(
            rank=3,
            factor_id="industrial_reduction.percent",
            label="Industrial activity reduction (percent)",
            impact_pm25_pct=0.0,
            impact_pm25_abs=0.0,
            direction="neutral",
            confidence="medium",
            score=0.0,
            importance_share_pct=0.0,
        ),
    ]


def test_build_summary_reports_no_measurable_change_when_all_negligible() -> None:
    problem = default_sensitivity_problem(reference_value=20.0)
    summary = build_summary(
        _negligible_rankings(),
        [],
        problem,
        warnings=("Sensitivity covariates missing for: greening (sat_ndvi_mean).",),
    )

    assert "No policy lever produced a measurable PM2.5 change" in summary.headline
    assert "no measurable PM2.5 change" in summary.bullets[0]
    assert "ranked first only because other levers" in summary.bullets[0]
    assert any("covariates" in bullet.lower() for bullet in summary.bullets)
    assert any("sat_ndvi_mean" in bullet for bullet in summary.bullets)


def test_build_summary_keeps_strongest_headline_for_meaningful_impacts() -> None:
    problem = default_sensitivity_problem(reference_value=20.0)
    rankings = [
        FactorRanking(
            rank=1,
            factor_id="traffic_reduction.percent",
            label="Traffic reduction (percent)",
            impact_pm25_pct=-4.5,
            impact_pm25_abs=-1.2,
            direction="reduces",
            confidence="high",
            score=4.5,
            importance_share_pct=70.0,
        ),
    ]
    summary = build_summary(rankings, [], problem)

    assert "strongest policy lever" in summary.headline
    assert "-4.5%" in summary.bullets[0]


def test_build_summary_includes_ci_in_headline_when_present() -> None:
    problem = default_sensitivity_problem(reference_value=20.0)
    rankings = [
        FactorRanking(
            rank=1,
            factor_id="traffic_reduction.percent",
            label="Traffic reduction (percent)",
            impact_pm25_pct=-4.5,
            impact_pm25_abs=-1.2,
            direction="reduces",
            confidence="high",
            score=4.5,
            importance_share_pct=70.0,
            impact_intervals=(
                {
                    "metric": "delta_pm25_pct",
                    "point": -4.5,
                    "lower": -6.1,
                    "upper": -2.9,
                    "level": 0.95,
                    "n_samples": 4,
                    "method": "percentile",
                },
            ),
        ),
    ]
    summary = build_summary(rankings, [], problem)

    assert "95% CI" in summary.headline
    assert "-6.1%" in summary.headline
    assert "-2.9%" in summary.headline


def test_build_summary_includes_ci_in_bullets_when_present() -> None:
    problem = default_sensitivity_problem(reference_value=20.0)
    rankings = [
        FactorRanking(
            rank=1,
            factor_id="traffic_reduction.percent",
            label="Traffic reduction (percent)",
            impact_pm25_pct=-4.5,
            impact_pm25_abs=-1.2,
            direction="reduces",
            confidence="high",
            score=4.5,
            importance_share_pct=70.0,
            impact_intervals=(
                {
                    "metric": "delta_pm25_pct",
                    "point": -4.5,
                    "lower": -6.1,
                    "upper": -2.9,
                    "level": 0.95,
                    "n_samples": 4,
                    "method": "percentile",
                },
            ),
        ),
    ]
    summary = build_summary(rankings, [], problem)

    assert "95% CI" in summary.bullets[0]
    assert "-6.1%" in summary.bullets[0]
    assert "-2.9%" in summary.bullets[0]


def test_build_summary_graceful_fallback_when_no_intervals() -> None:
    problem = default_sensitivity_problem(reference_value=20.0)
    rankings = [
        FactorRanking(
            rank=1,
            factor_id="traffic_reduction.percent",
            label="Traffic reduction (percent)",
            impact_pm25_pct=-4.5,
            impact_pm25_abs=-1.2,
            direction="reduces",
            confidence="high",
            score=4.5,
            importance_share_pct=70.0,
            impact_intervals=(),
        ),
    ]
    summary = build_summary(rankings, [], problem)

    assert "95% CI" not in summary.headline
    assert "-4.5%" in summary.headline


def test_build_summary_wide_interval_caveat() -> None:
    problem = default_sensitivity_problem(reference_value=20.0)
    rankings = [
        FactorRanking(
            rank=1,
            factor_id="traffic_reduction.percent",
            label="Traffic reduction (percent)",
            impact_pm25_pct=-4.5,
            impact_pm25_abs=-1.2,
            direction="reduces",
            confidence="high",
            score=4.5,
            importance_share_pct=70.0,
            impact_intervals=(
                {
                    "metric": "delta_pm25_pct",
                    "point": -4.5,
                    "lower": -15.0,
                    "upper": 6.0,
                    "level": 0.95,
                    "n_samples": 4,
                    "method": "percentile",
                },
            ),
        ),
    ]
    summary = build_summary(rankings, [], problem)

    assert any("Wide intervals" in b for b in summary.bullets)
