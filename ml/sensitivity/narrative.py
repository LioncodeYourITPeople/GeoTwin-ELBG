"""Plain-language summaries for non-technical stakeholders."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ml.sensitivity.problem import SensitivityProblem
from ml.sensitivity.quantify import QuantifiedImpact
from ml.sensitivity.rank import FactorRanking
from ml.sensitivity.types import NEGLIGIBLE_PM25_ABS, NEGLIGIBLE_PM25_PCT

CAVEAT_EN = (
    "Estimates are derived from statistical models (Service 1) and are not "
    "physical simulations. Use them to compare policy levers, not as exact forecasts."
)

COVARIATE_HINT = (
    "Levers with 0% change usually mean required covariates are missing from the "
    "training dataset (OSM for traffic, Sentinel for greening/industrial). "
    "Rebuild the dataset after running the data pipelines."
)

WIDE_INTERVAL_HINT = (
    "Wide intervals reflect disagreement across pilot sites and forecast horizons."
)


@dataclass(frozen=True, slots=True)
class SensitivitySummary:
    """Structured narrative for sensitivity study results."""

    headline: str
    bullets: tuple[str, ...]
    caveat: str
    locale: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "headline": self.headline,
            "bullets": list(self.bullets),
            "caveat": self.caveat,
            "locale": self.locale,
        }


def is_negligible_impact(
    impact_pm25_pct: float | None,
    impact_pm25_abs: float,
) -> bool:
    """Return True when a lever's PM2.5 effect is too small to report meaningfully."""
    if impact_pm25_pct is not None:
        return abs(impact_pm25_pct) < NEGLIGIBLE_PM25_PCT
    return abs(impact_pm25_abs) < NEGLIGIBLE_PM25_ABS


def _is_negligible(rank: FactorRanking) -> bool:
    return is_negligible_impact(rank.impact_pm25_pct, rank.impact_pm25_abs)


def _format_pct(value: float | None) -> str:
    if value is None:
        return "—"
    if abs(value) < NEGLIGIBLE_PM25_PCT:
        return "0.0%"
    if abs(value) < 1.0:
        sign = "+" if value > 0 else ""
        return f"{sign}{value:.2f}%"
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.1f}%"


def _find_ci(rank: FactorRanking, metric: str = "delta_pm25_pct") -> dict[str, Any] | None:
    """Find the confidence interval for a given metric from a ranking's intervals."""
    for iv in rank.impact_intervals:
        if iv.get("metric") == metric:
            return iv
    return None


def _format_pct_with_ci(
    value: float | None,
    ci: dict[str, Any] | None,
) -> str:
    """Format a percentage value with optional CI suffix."""
    base = _format_pct(value)
    if ci is None or value is None:
        return base
    level_pct = int(ci.get("level", 0.95) * 100)
    lower = ci.get("lower", 0.0)
    upper = ci.get("upper", 0.0)
    return f"{base} ({level_pct}% CI: {_format_pct(lower)} to {_format_pct(upper)})"


def _is_wide_interval(ci: dict[str, Any] | None) -> bool:
    """Return True when the CI width exceeds 60% of the point estimate magnitude."""
    if ci is None:
        return False
    point = abs(ci.get("point", 0.0))
    if point < NEGLIGIBLE_PM25_PCT:
        return False
    width = abs(ci.get("upper", 0.0) - ci.get("lower", 0.0))
    return width / point > 0.6


def _headline_all_negligible(problem: SensitivityProblem) -> str:
    ref = problem.reference_value
    return (
        f"No policy lever produced a measurable PM2.5 change at a {ref:.0f}% "
        "intervention level in this study."
    )


def _headline(top: FactorRanking, problem: SensitivityProblem) -> str:
    if _is_negligible(top):
        return _headline_all_negligible(problem)

    direction_word = {
        "reduces": "reduces",
        "increases": "increases",
        "neutral": "has little effect on",
    }[top.direction]
    ci = _find_ci(top, "delta_pm25_pct")
    pct = _format_pct_with_ci(top.impact_pm25_pct, ci)
    ref = problem.reference_value
    return (
        f"{top.label} is the strongest policy lever: it {direction_word} "
        f"PM2.5 by {pct} at a {ref:.0f}% intervention level."
    )


def _bullet(
    rank: FactorRanking,
    problem: SensitivityProblem,
    *,
    all_negligible: bool,
) -> str:
    ref = problem.reference_value
    if _is_negligible(rank):
        parts = [f"{rank.label}: no measurable PM2.5 change at {ref:.0f}% intervention"]
        if all_negligible and rank.rank == 1 and rank.importance_share_pct is not None:
            parts.append(
                "ranked first only because other levers also had no model response",
            )
        return " — ".join(parts)

    ci = _find_ci(rank, "delta_pm25_pct")
    pct = _format_pct_with_ci(rank.impact_pm25_pct, ci)
    parts = [f"{rank.label}: {pct} PM2.5 change at {ref:.0f}% intervention"]
    if rank.importance_share_pct is not None and not _is_negligible(rank):
        parts.append(f"contributes ~{rank.importance_share_pct:.0f}% of outcome variation")
    return " — ".join(parts)


def _warning_bullets(warnings: tuple[str, ...]) -> tuple[str, ...]:
    unique = []
    seen: set[str] = set()
    for warning in warnings:
        normalized = warning.strip()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        unique.append(normalized)
    return tuple(unique[:2])


def _any_wide_interval(rankings: list[FactorRanking]) -> bool:
    for rank in rankings:
        ci = _find_ci(rank, "delta_pm25_pct")
        if _is_wide_interval(ci):
            return True
    return False


def build_summary(
    rankings: list[FactorRanking],
    quantified: list[QuantifiedImpact],
    problem: SensitivityProblem,
    *,
    locale: str = "en",
    top_n: int = 3,
    warnings: tuple[str, ...] = (),
) -> SensitivitySummary:
    """Build headline and bullet summary for dashboard display."""
    _ = quantified
    if not rankings:
        return SensitivitySummary(
            headline="No sensitivity results available.",
            bullets=(),
            caveat=CAVEAT_EN,
            locale=locale,
        )

    all_negligible = all(_is_negligible(rank) for rank in rankings)
    top = rankings[0]
    headline = _headline(top, problem)
    bullets = [
        _bullet(item, problem, all_negligible=all_negligible)
        for item in rankings[:top_n]
    ]
    if all_negligible:
        bullets.append(COVARIATE_HINT)
    if _any_wide_interval(rankings[:top_n]):
        bullets.append(WIDE_INTERVAL_HINT)
    bullets.extend(_warning_bullets(warnings))

    return SensitivitySummary(
        headline=headline,
        bullets=tuple(bullets),
        caveat=CAVEAT_EN,
        locale=locale,
    )
