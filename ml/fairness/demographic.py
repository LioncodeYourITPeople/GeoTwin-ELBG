"""Aggregate Eurostat demographic-context slices (no individual profiling)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from ml.forest.risk import RiskLabelConfig, derive_risk_labels, label_distribution

_DEFAULT_MIN_N = 30


def risk_label_rates_by_demo_bin(
    frame: pd.DataFrame,
    *,
    col_name: str,
    thresholds: tuple[float, ...] = (0.18, 0.22),
    config: RiskLabelConfig | None = None,
    min_n: int = _DEFAULT_MIN_N,
    high_risk_spread_threshold: float = 0.15,
) -> dict[str, Any]:
    """Risk-label distribution within each Eurostat aggregate bin.

    Uses only the pre-computed aggregate ``eurostat_elderly_share`` or
    ``eurostat_children_share`` columns — never individual-level demographics.
    """
    if frame.empty or col_name not in frame.columns:
        return {"bins": {}, "flags": []}

    labels = derive_risk_labels(frame, config=config)
    bin_edges = sorted(set([-float("inf")] + list(thresholds) + [float("inf")]))
    bin_names: list[str] = []
    for i in range(len(bin_edges) - 1):
        lo = bin_edges[i]
        hi = bin_edges[i + 1]
        if lo == -float("inf"):
            bin_names.append(f"<{hi}")
        elif hi == float("inf"):
            bin_names.append(f">={lo}")
        else:
            bin_names.append(f"{lo}-{hi}")

    tmp = frame.copy()
    tmp["_bin"] = pd.cut(tmp[col_name], bins=bin_edges, labels=bin_names, include_lowest=True, right=False)

    bins: dict[str, dict[str, Any]] = {}
    flags: list[str] = []
    for name in bin_names:
        mask = tmp["_bin"] == name
        n = int(mask.sum())
        if n < min_n:
            bins[name] = {"n": n, "note": "insufficient_n"}
            continue
        sub = labels[mask]
        bins[name] = {
            "n": n,
            "label_distribution": label_distribution(sub),
            "high_risk_share": float((sub == 2).mean()) if n > 0 else 0.0,
        }

    high_risk_shares = [
        v["high_risk_share"]
        for v in bins.values()
        if isinstance(v, dict) and "high_risk_share" in v and v.get("n", 0) >= min_n
    ]
    if len(high_risk_shares) >= 2:
        spread = max(high_risk_shares) - min(high_risk_shares)
        if spread > high_risk_spread_threshold:
            flags.append(
                f"High-risk label share spread {spread:.3f} across "
                f"{col_name} bins"
            )

    return {"bins": bins, "flags": flags}
