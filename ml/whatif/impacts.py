"""Compute indicator impacts from scenario simulation results."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

from ml.data.schema import PRIMARY_POLLUTANT_COLUMNS
from ml.forest.risk import RISK_LEVEL_NAMES
from ml.inference.lstm import ForecastPoint, LstmForecastResult
from ml.inference.risk import RiskScorePoint, RiskScoreResult
from ml.whatif.pollutant_impacts import (
    forecast_pollutant_triple,
    pct_delta,
    pollutant_float,
    risk_pollutant_triple,
)
from ml.whatif.simulate import SimulationResult

Trend = Literal["improved", "worsened", "unchanged"]


@dataclass(frozen=True, slots=True)
class ImpactSummary:
    pilot_case: str
    horizon_hours: int
    baseline_pm25: float
    scenario_pm25: float
    delta_pm25: float
    delta_pm25_pct: float | None
    baseline_no2: float
    scenario_no2: float
    delta_no2: float
    delta_no2_pct: float | None
    baseline_pm10: float
    scenario_pm10: float
    delta_pm10: float
    delta_pm10_pct: float | None
    baseline_o3: float
    scenario_o3: float
    delta_o3: float
    delta_o3_pct: float | None
    baseline_risk_level: str | None
    scenario_risk_level: str | None
    risk_level_change: str | None
    trend: Trend
    longitude: float | None = None
    latitude: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _forecast_lookup(
    forecasts: list[ForecastPoint],
) -> dict[tuple[str, int], ForecastPoint]:
    return {(point.pilot_case, point.horizon_hours): point for point in forecasts}


def _risk_lookup(scores: list[RiskScorePoint]) -> dict[str, RiskScorePoint]:
    return {point.pilot_case: point for point in scores}


def _risk_level_change(baseline: str | None, scenario: str | None) -> str | None:
    if baseline is None or scenario is None:
        return None
    if baseline == scenario:
        return "unchanged"
    try:
        base_idx = RISK_LEVEL_NAMES.index(baseline)
        scen_idx = RISK_LEVEL_NAMES.index(scenario)
    except ValueError:
        return f"{baseline}->{scenario}"
    if scen_idx > base_idx:
        return "increased"
    if scen_idx < base_idx:
        return "decreased"
    return "unchanged"


def _trend(
    delta_pm25: float,
    delta_no2: float,
    risk_change: str | None,
    *,
    delta_pm10: float = 0.0,
    delta_o3: float = 0.0,
) -> Trend:
    pollution_delta = (delta_pm25 + delta_no2 + delta_pm10 + delta_o3) / 4.0
    if pollution_delta < -0.01:
        return "improved"
    if pollution_delta > 0.01:
        return "worsened"
    if risk_change == "increased":
        return "worsened"
    if risk_change == "decreased":
        return "improved"
    return "unchanged"


def _risk_only_impacts(
    simulation: SimulationResult,
) -> list[ImpactSummary]:
    """Fallback when LSTM forecasts are unavailable but RF risk scores exist."""
    baseline_risks = _risk_lookup(simulation.baseline_risk.scores)
    scenario_risks = _risk_lookup(simulation.scenario_risk.scores)
    pilot_cases = set(baseline_risks) | set(scenario_risks)
    impacts: list[ImpactSummary] = []

    for pilot_case in sorted(pilot_cases):
        base_risk = baseline_risks.get(pilot_case)
        scen_risk = scenario_risks.get(pilot_case)
        if base_risk is None or scen_risk is None:
            continue

        risk_change = _risk_level_change(
            base_risk.predicted_risk_level,
            scen_risk.predicted_risk_level,
        )
        (
            baseline_pm25,
            scenario_pm25,
            delta_pm25,
            delta_pm25_pct,
        ) = risk_pollutant_triple(base_risk, scen_risk, "pm25")
        (
            baseline_no2,
            scenario_no2,
            delta_no2,
            delta_no2_pct,
        ) = risk_pollutant_triple(base_risk, scen_risk, "no2")
        (
            baseline_pm10,
            scenario_pm10,
            delta_pm10,
            delta_pm10_pct,
        ) = risk_pollutant_triple(base_risk, scen_risk, "pm10")
        baseline_o3, scenario_o3, delta_o3, delta_o3_pct = risk_pollutant_triple(
            base_risk,
            scen_risk,
            "o3",
        )

        impacts.append(
            ImpactSummary(
                pilot_case=pilot_case,
                horizon_hours=0,
                baseline_pm25=baseline_pm25,
                scenario_pm25=scenario_pm25,
                delta_pm25=delta_pm25,
                delta_pm25_pct=delta_pm25_pct,
                baseline_no2=baseline_no2,
                scenario_no2=scenario_no2,
                delta_no2=delta_no2,
                delta_no2_pct=delta_no2_pct,
                baseline_pm10=baseline_pm10,
                scenario_pm10=scenario_pm10,
                delta_pm10=delta_pm10,
                delta_pm10_pct=delta_pm10_pct,
                baseline_o3=baseline_o3,
                scenario_o3=scenario_o3,
                delta_o3=delta_o3,
                delta_o3_pct=delta_o3_pct,
                baseline_risk_level=base_risk.predicted_risk_level,
                scenario_risk_level=scen_risk.predicted_risk_level,
                risk_level_change=risk_change,
                trend=_trend(
                    delta_pm25,
                    delta_no2,
                    risk_change,
                    delta_pm10=delta_pm10,
                    delta_o3=delta_o3,
                ),
                longitude=float(scen_risk.longitude),
                latitude=float(scen_risk.latitude),
            ),
        )

    return impacts


def compute_impacts(
    simulation: SimulationResult,
    *,
    forecast_horizons_hours: tuple[int, ...] = (48, 72),
) -> list[ImpactSummary]:
    """Derive per-pilot, per-horizon impact summaries from a simulation."""
    baseline_forecasts = _forecast_lookup(simulation.baseline_forecast.forecasts)
    scenario_forecasts = _forecast_lookup(simulation.scenario_forecast.forecasts)
    baseline_risks = _risk_lookup(simulation.baseline_risk.scores)
    scenario_risks = _risk_lookup(simulation.scenario_risk.scores)

    impacts: list[ImpactSummary] = []
    pilot_cases = {
        point.pilot_case
        for point in simulation.scenario_forecast.forecasts
    } | set(scenario_risks.keys())

    for pilot_case in sorted(pilot_cases):
        base_risk = baseline_risks.get(pilot_case)
        scen_risk = scenario_risks.get(pilot_case)
        risk_change = _risk_level_change(
            base_risk.predicted_risk_level if base_risk else None,
            scen_risk.predicted_risk_level if scen_risk else None,
        )

        for horizon_hours in forecast_horizons_hours:
            base_point = baseline_forecasts.get((pilot_case, horizon_hours))
            scen_point = scenario_forecasts.get((pilot_case, horizon_hours))
            if base_point is None or scen_point is None:
                continue

            (
                baseline_pm25,
                scenario_pm25,
                delta_pm25,
                delta_pm25_pct,
            ) = forecast_pollutant_triple(base_point, scen_point, "pm25")
            baseline_no2, scenario_no2, delta_no2, delta_no2_pct = forecast_pollutant_triple(
                base_point,
                scen_point,
                "no2",
            )
            (
                baseline_pm10,
                scenario_pm10,
                delta_pm10,
                delta_pm10_pct,
            ) = forecast_pollutant_triple(base_point, scen_point, "pm10")
            baseline_o3, scenario_o3, delta_o3, delta_o3_pct = forecast_pollutant_triple(
                base_point,
                scen_point,
                "o3",
            )
            impacts.append(
                ImpactSummary(
                    pilot_case=pilot_case,
                    horizon_hours=horizon_hours,
                    baseline_pm25=baseline_pm25,
                    scenario_pm25=scenario_pm25,
                    delta_pm25=delta_pm25,
                    delta_pm25_pct=delta_pm25_pct,
                    baseline_no2=baseline_no2,
                    scenario_no2=scenario_no2,
                    delta_no2=delta_no2,
                    delta_no2_pct=delta_no2_pct,
                    baseline_pm10=baseline_pm10,
                    scenario_pm10=scenario_pm10,
                    delta_pm10=delta_pm10,
                    delta_pm10_pct=delta_pm10_pct,
                    baseline_o3=baseline_o3,
                    scenario_o3=scenario_o3,
                    delta_o3=delta_o3,
                    delta_o3_pct=delta_o3_pct,
                    baseline_risk_level=base_risk.predicted_risk_level if base_risk else None,
                    scenario_risk_level=scen_risk.predicted_risk_level if scen_risk else None,
                    risk_level_change=risk_change,
                    trend=_trend(
                        delta_pm25,
                        delta_no2,
                        risk_change,
                        delta_pm10=delta_pm10,
                        delta_o3=delta_o3,
                    ),
                    longitude=float(scen_point.longitude),
                    latitude=float(scen_point.latitude),
                ),
            )

    if not impacts:
        impacts = _risk_only_impacts(simulation)

    return impacts


def impacts_to_dicts(impacts: list[ImpactSummary]) -> list[dict[str, Any]]:
    return [impact.to_dict() for impact in impacts]


def normalize_impact_record(raw: dict[str, Any]) -> dict[str, Any]:
    """Coerce stored impact payloads to the air-quality ImpactSummary schema."""
    if not isinstance(raw, dict):
        return {
            "pilot_case": "unknown",
            "horizon_hours": 0,
            "baseline_pm25": 0.0,
            "scenario_pm25": 0.0,
            "delta_pm25": 0.0,
            "delta_pm25_pct": None,
            "baseline_no2": 0.0,
            "scenario_no2": 0.0,
            "delta_no2": 0.0,
            "delta_no2_pct": None,
            "baseline_pm10": 0.0,
            "scenario_pm10": 0.0,
            "delta_pm10": 0.0,
            "delta_pm10_pct": None,
            "baseline_o3": 0.0,
            "scenario_o3": 0.0,
            "delta_o3": 0.0,
            "delta_o3_pct": None,
            "baseline_risk_level": None,
            "scenario_risk_level": None,
            "risk_level_change": None,
            "trend": "unchanged",
        }

    def _num(*keys: str, default: float = 0.0) -> float:
        for key in keys:
            if key in raw and raw[key] is not None:
                try:
                    return float(raw[key])
                except (TypeError, ValueError):
                    continue
        return default

    def _opt_num(*keys: str) -> float | None:
        for key in keys:
            if key in raw and raw[key] is not None:
                try:
                    return float(raw[key])
                except (TypeError, ValueError):
                    continue
        return None

    baseline_pm25 = _num("baseline_pm25")
    scenario_pm25 = _num("scenario_pm25")
    delta_pm25 = _opt_num("delta_pm25")
    if delta_pm25 is None:
        delta_pm25 = scenario_pm25 - baseline_pm25

    baseline_no2 = _num("baseline_no2")
    scenario_no2 = _num("scenario_no2")
    delta_no2 = _opt_num("delta_no2")
    if delta_no2 is None:
        delta_no2 = scenario_no2 - baseline_no2

    baseline_pm10 = _num("baseline_pm10")
    scenario_pm10 = _num("scenario_pm10")
    delta_pm10 = _opt_num("delta_pm10")
    if delta_pm10 is None:
        delta_pm10 = scenario_pm10 - baseline_pm10

    baseline_o3 = _num("baseline_o3")
    scenario_o3 = _num("scenario_o3")
    delta_o3 = _opt_num("delta_o3")
    if delta_o3 is None:
        delta_o3 = scenario_o3 - baseline_o3

    return {
        "pilot_case": str(raw.get("pilot_case") or "unknown"),
        "horizon_hours": int(raw.get("horizon_hours") or 0),
        "baseline_pm25": baseline_pm25,
        "scenario_pm25": scenario_pm25,
        "delta_pm25": float(delta_pm25),
        "delta_pm25_pct": _opt_num("delta_pm25_pct"),
        "baseline_no2": baseline_no2,
        "scenario_no2": scenario_no2,
        "delta_no2": float(delta_no2),
        "delta_no2_pct": _opt_num("delta_no2_pct"),
        "baseline_pm10": baseline_pm10,
        "scenario_pm10": scenario_pm10,
        "delta_pm10": float(delta_pm10),
        "delta_pm10_pct": _opt_num("delta_pm10_pct"),
        "baseline_o3": baseline_o3,
        "scenario_o3": scenario_o3,
        "delta_o3": float(delta_o3),
        "delta_o3_pct": _opt_num("delta_o3_pct"),
        "baseline_risk_level": raw.get("baseline_risk_level"),
        "scenario_risk_level": raw.get("scenario_risk_level"),
        "risk_level_change": raw.get("risk_level_change"),
        "trend": str(raw.get("trend") or "unchanged"),
        "longitude": _opt_num("longitude"),
        "latitude": _opt_num("latitude"),
    }


def normalize_impacts(raw_impacts: list[Any] | None) -> list[dict[str, Any]]:
    if not raw_impacts:
        return []
    return [
        normalize_impact_record(item if isinstance(item, dict) else {})
        for item in raw_impacts
    ]


def aggregate_metrics(
    baseline_forecast: LstmForecastResult,
    scenario_forecast: LstmForecastResult,
    baseline_risk: RiskScoreResult,
    scenario_risk: RiskScoreResult,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build baseline and scenario metric summaries for persistence."""
    baseline = {
        "forecast_points": len(baseline_forecast.forecasts),
        "risk_scores": len(baseline_risk.scores),
        "high_risk_pilots": list(baseline_risk.high_risk_pilots),
        **{
            f"avg_{pollutant}": _avg_forecast(baseline_forecast, pollutant)
            for pollutant in PRIMARY_POLLUTANT_COLUMNS
        },
    }
    scenario = {
        "forecast_points": len(scenario_forecast.forecasts),
        "risk_scores": len(scenario_risk.scores),
        "high_risk_pilots": list(scenario_risk.high_risk_pilots),
        **{
            f"avg_{pollutant}": _avg_forecast(scenario_forecast, pollutant)
            for pollutant in PRIMARY_POLLUTANT_COLUMNS
        },
    }
    return baseline, scenario


def _avg_forecast(result: LstmForecastResult, field: str) -> float | None:
    if not result.forecasts:
        return None
    values = [
        value
        for point in result.forecasts
        if (value := getattr(point, field, None)) is not None
    ]
    if not values:
        return None
    return float(sum(values) / len(values))
