"""Tests for what-if impact calculations."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from ml.inference.lstm import ForecastPoint, LstmForecastResult
from ml.inference.risk import RiskScorePoint, RiskScoreResult
from ml.whatif.impacts import compute_impacts
from ml.whatif.simulate import SimulationResult


def _forecast(
    pilot_case: str,
    horizon_hours: int,
    pm25: float,
    no2: float,
) -> ForecastPoint:
    origin = datetime(2025, 6, 1, tzinfo=UTC)
    return ForecastPoint(
        pilot_case=pilot_case,
        horizon_hours=horizon_hours,
        pm25=pm25,
        no2=no2,
        pm10=None,
        o3=None,
        origin_at=origin,
        forecast_at=origin,
        longitude=24.0,
        latitude=41.0,
        municipality=pilot_case,
        country_code="GR",
    )


def _risk(pilot_case: str, level: str) -> RiskScorePoint:
    return RiskScorePoint(
        pilot_case=pilot_case,
        predicted_risk_level=level,
        vulnerability_score=0.5,
        pm25=20.0,
        no2=15.0,
        pm10=None,
        o3=None,
        observed_at=datetime(2025, 6, 1, tzinfo=UTC),
        longitude=24.0,
        latitude=41.0,
        municipality=pilot_case,
        country_code="GR",
    )


def _simulation() -> SimulationResult:
    baseline_forecast = LstmForecastResult(
        model_dir=Path("."),
        model_version="v1",
        forecasts=[
            _forecast("nestos", 48, 40.0, 30.0),
            _forecast("nestos", 72, 42.0, 32.0),
        ],
    )
    scenario_forecast = LstmForecastResult(
        model_dir=Path("."),
        model_version="v1",
        forecasts=[
            _forecast("nestos", 48, 35.0, 25.0),
            _forecast("nestos", 72, 36.0, 26.0),
        ],
    )
    baseline_risk = RiskScoreResult(
        model_dir=Path("."),
        scores=[_risk("nestos", "moderate")],
    )
    scenario_risk = RiskScoreResult(
        model_dir=Path("."),
        scores=[_risk("nestos", "low")],
    )
    return SimulationResult(
        baseline_frame=pd.DataFrame(),
        scenario_frame=pd.DataFrame(),
        baseline_forecast=baseline_forecast,
        scenario_forecast=scenario_forecast,
        baseline_risk=baseline_risk,
        scenario_risk=scenario_risk,
        perturbation={"columns_changed": []},
    )


def test_compute_impacts_delta_and_trend() -> None:
    impacts = compute_impacts(_simulation(), forecast_horizons_hours=(48, 72))
    assert len(impacts) == 2

    impact_48 = next(item for item in impacts if item.horizon_hours == 48)
    assert impact_48.delta_pm25 == -5.0
    assert impact_48.delta_pm25_pct == -12.5
    assert impact_48.delta_no2 == -5.0
    assert impact_48.risk_level_change == "decreased"
    assert impact_48.trend == "improved"
    assert impact_48.longitude == 24.0
    assert impact_48.latitude == 41.0


def test_compute_impacts_worsened_trend() -> None:
    simulation = _simulation()
    simulation.scenario_forecast.forecasts = [
        _forecast("nestos", 48, 50.0, 40.0),
        _forecast("nestos", 72, 55.0, 45.0),
    ]
    simulation.scenario_risk.scores = [_risk("nestos", "high")]
    impacts = compute_impacts(simulation, forecast_horizons_hours=(48,))
    assert impacts[0].trend == "worsened"
    assert impacts[0].risk_level_change == "increased"


def test_compute_impacts_risk_only_fallback() -> None:
    simulation = _simulation()
    simulation.baseline_forecast.forecasts = []
    simulation.scenario_forecast.forecasts = []
    simulation.baseline_risk.scores = [_risk("nestos", "moderate"), _risk("sandanski", "low")]
    simulation.scenario_risk.scores = [_risk("nestos", "low"), _risk("sandanski", "low")]

    impacts = compute_impacts(simulation, forecast_horizons_hours=(48, 72))

    assert len(impacts) == 2
    assert all(impact.horizon_hours == 0 for impact in impacts)
    nestos = next(item for item in impacts if item.pilot_case == "nestos")
    assert nestos.longitude == 24.0
    assert nestos.latitude == 41.0
    assert nestos.risk_level_change == "decreased"
    assert nestos.trend == "improved"
