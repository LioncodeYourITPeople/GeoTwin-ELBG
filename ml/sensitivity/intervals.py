"""Confidence interval computation from cross-unit dispersion."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Sequence

import numpy as np


@dataclass(frozen=True, slots=True)
class ImpactInterval:
    """Confidence interval for an impact metric."""

    metric: str
    point: float
    lower: float
    upper: float
    level: float = 0.95
    n_samples: int = 0
    method: str = "percentile"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_interval(
    samples: Sequence[float] | None,
    metric: str,
    point: float,
    *,
    level: float = 0.95,
) -> ImpactInterval | None:
    """Compute a confidence interval from cross-unit sample values.

    Rules:
      - n >= 4: percentile method (2.5th / 97.5th for 95% CI).
      - n == 2 or 3: min/max (documented as conservative range).
      - n < 2: return None (no interval available).

    Returns None when samples are insufficient.
    """
    if samples is None or len(samples) < 2:
        return None

    n = len(samples)
    sorted_vals = sorted(float(value) for value in samples)

    if n >= 4:
        tail_pct = ((1.0 - level) / 2.0) * 100.0
        lower = float(np.percentile(sorted_vals, tail_pct))
        upper = float(np.percentile(sorted_vals, 100.0 - tail_pct))
        method = "percentile"
    else:
        lower = sorted_vals[0]
        upper = sorted_vals[-1]
        method = "minmax"

    return ImpactInterval(
        metric=metric,
        point=point,
        lower=lower,
        upper=upper,
        level=level,
        n_samples=n,
        method=method,
    )


def compute_impact_intervals(
    *,
    pm25_pct_samples: tuple[float, ...] | None,
    pm25_abs_samples: tuple[float, ...] | None,
    point_pm25_pct: float | None,
    point_pm25_abs: float,
    level: float = 0.95,
) -> list[ImpactInterval]:
    """Build CI list for both percentage and absolute PM2.5 metrics."""
    intervals: list[ImpactInterval] = []

    pct_ci = compute_interval(pm25_pct_samples, "delta_pm25_pct", point_pm25_pct or 0.0, level=level)
    if pct_ci is not None:
        intervals.append(pct_ci)

    abs_ci = compute_interval(pm25_abs_samples, "delta_pm25", point_pm25_abs, level=level)
    if abs_ci is not None:
        intervals.append(abs_ci)

    return intervals
