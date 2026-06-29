"""Plain-language summaries for non-technical stakeholders."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ml.sensitivity.problem import SensitivityProblem
from ml.sensitivity.quantify import QuantifiedImpact
from ml.sensitivity.rank import FactorRanking

CAVEAT_EN = (
    "Estimates are derived from statistical models (Service 1) and are not "
    "physical simulations. Use them to compare policy levers, not as exact forecasts."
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


def _format_pct(value: float | None) -> str:
    if value is None:
        return "—"
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.1f}%"


def _headline(top: FactorRanking, problem: SensitivityProblem) -> str:
    direction_word = {
        "reduces": "reduces",
        "increases": "increases",
        "neutral": "has little effect on",
    }[top.direction]
    pct = _format_pct(top.impact_pm25_pct)
    ref = problem.reference_value
    return (
        f"{top.label} is the strongest policy lever: it {direction_word} "
        f"PM2.5 by {pct} at a {ref:.0f}% intervention level."
    )


def _bullet(rank: FactorRanking, problem: SensitivityProblem) -> str:
    pct = _format_pct(rank.impact_pm25_pct)
    ref = problem.reference_value
    parts = [
        f"{rank.label}: {pct} PM2.5 change at {ref:.0f}% intervention",
    ]
    if rank.importance_share_pct is not None:
        parts.append(f"contributes ~{rank.importance_share_pct:.0f}% of outcome variation")
    return " — ".join(parts)


def build_summary(
    rankings: list[FactorRanking],
    quantified: list[QuantifiedImpact],
    problem: SensitivityProblem,
    *,
    locale: str = "en",
    top_n: int = 3,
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

    top = rankings[0]
    headline = _headline(top, problem)
    bullets = tuple(_bullet(item, problem) for item in rankings[:top_n])
    return SensitivitySummary(
        headline=headline,
        bullets=bullets,
        caveat=CAVEAT_EN,
        locale=locale,
    )
