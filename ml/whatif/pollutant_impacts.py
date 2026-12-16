"""Shared helpers for primary-pollutant impact deltas."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ml.inference.lstm import ForecastPoint
    from ml.inference.risk import RiskScorePoint


def pct_delta(baseline: float, scenario: float) -> float | None:
    if baseline == 0:
        return None
    return ((scenario - baseline) / baseline) * 100.0


def pollutant_float(value: float | None) -> float:
    return float(value or 0.0)


def forecast_pollutant_triple(
    base_point: ForecastPoint,
    scen_point: ForecastPoint,
    pollutant: str,
) -> tuple[float, float, float, float | None]:
    baseline = pollutant_float(getattr(base_point, pollutant, None))
    scenario = pollutant_float(getattr(scen_point, pollutant, None))
    delta = scenario - baseline
    return baseline, scenario, delta, pct_delta(baseline, scenario)


def risk_pollutant_triple(
    base_risk: RiskScorePoint,
    scen_risk: RiskScorePoint,
    pollutant: str,
) -> tuple[float, float, float, float | None]:
    baseline = pollutant_float(getattr(base_risk, pollutant, None))
    scenario = pollutant_float(getattr(scen_risk, pollutant, None))
    delta = scenario - baseline
    return baseline, scenario, delta, pct_delta(baseline, scenario)