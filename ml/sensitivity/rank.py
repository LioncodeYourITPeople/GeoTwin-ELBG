"""Rank policy factors by decisive impact."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

from ml.sensitivity.types import NEGLIGIBLE_PM25_ABS, NEGLIGIBLE_PM25_PCT
from ml.sensitivity.oat import OATResult
from ml.sensitivity.problem import SensitivityProblem
from ml.sensitivity.quantify import QuantifiedImpact
from ml.sensitivity.types import SobolResult

RankingMethod = Literal["oat", "sobol", "combined"]
Confidence = Literal["high", "medium", "low"]
Direction = Literal["reduces", "increases", "neutral"]


@dataclass(frozen=True, slots=True)
class FactorRanking:
    """Ranked policy factor with quantified impact."""

    rank: int
    factor_id: str
    label: str
    impact_pm25_pct: float | None
    impact_pm25_abs: float
    direction: Direction
    confidence: Confidence
    score: float
    importance_share_pct: float | None = None
    impact_intervals: tuple[dict[str, Any], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _direction(impact_pm25_pct: float | None, impact_pm25_abs: float) -> Direction:
    if impact_pm25_pct is not None:
        if abs(impact_pm25_pct) < NEGLIGIBLE_PM25_PCT:
            return "neutral"
        if impact_pm25_pct < 0:
            return "reduces"
        if impact_pm25_pct > 0:
            return "increases"
        return "neutral"
    if abs(impact_pm25_abs) < NEGLIGIBLE_PM25_ABS:
        return "neutral"
    if impact_pm25_abs < 0:
        return "reduces"
    if impact_pm25_abs > 0:
        return "increases"
    return "neutral"


def _confidence_from_sobol(sobol_result: SobolResult | None, factor_id: str) -> Confidence:
    if sobol_result is None:
        return "medium"
    conf = sobol_result.total_order_conf.get(factor_id, 1.0)
    if conf <= 0.05:
        return "high"
    if conf <= 0.15:
        return "medium"
    return "low"


def _oat_score(curve_outputs: list[float]) -> float:
    if not curve_outputs:
        return 0.0
    return max(abs(value) for value in curve_outputs)


def rank_factors(
    oat_result: OATResult,
    quantified: list[QuantifiedImpact],
    problem: SensitivityProblem,
    sobol_result: SobolResult | None = None,
    *,
    method: RankingMethod = "combined",
) -> list[FactorRanking]:
    """Rank policy levers by impact magnitude."""
    quantified_by_param = {item.parameter: item for item in quantified}
    curve_by_param = {curve.parameter: curve for curve in oat_result.curves}
    label_by_param = {param.name: param.label for param in problem.parameters}

    scores: dict[str, float] = {}
    for param in problem.parameters:
        oat_score = _oat_score(curve_by_param[param.name].outputs)
        sobol_score = 0.0
        if sobol_result is not None:
            sobol_score = max(sobol_result.total_order.get(param.name, 0.0), 0.0) * 100.0

        if method == "oat":
            scores[param.name] = oat_score
        elif method == "sobol":
            scores[param.name] = sobol_score
        else:
            if sobol_result is not None:
                scores[param.name] = 0.6 * sobol_score + 0.4 * oat_score
            else:
                scores[param.name] = oat_score

    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    rankings: list[FactorRanking] = []
    for rank_index, (factor_id, score) in enumerate(ordered, start=1):
        quant = quantified_by_param.get(factor_id)
        impact_pm25_pct = quant.relative_delta_pm25_pct if quant else None
        impact_pm25_abs = quant.absolute_delta_pm25 if quant else 0.0
        intervals = (
            tuple(iv.to_dict() for iv in quant.impact_intervals)
            if quant
            else ()
        )
        rankings.append(
            FactorRanking(
                rank=rank_index,
                factor_id=factor_id,
                label=label_by_param.get(factor_id, factor_id),
                impact_pm25_pct=impact_pm25_pct,
                impact_pm25_abs=impact_pm25_abs,
                direction=_direction(impact_pm25_pct, impact_pm25_abs),
                confidence=_confidence_from_sobol(sobol_result, factor_id),
                score=score,
                importance_share_pct=quant.importance_share_pct if quant else None,
                impact_intervals=intervals,
            ),
        )
    return rankings
