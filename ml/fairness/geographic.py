"""Geographic subgroup fairness metrics for RF risk and LSTM forecast."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from ml.data.labels import label_raw_column
from ml.data.schema import VULNERABILITY_LABEL_COLUMNS
from ml.forest.evaluate import classification_metrics
from ml.forest.risk import (
    RISK_LEVEL_NAMES,
    RiskLabelConfig,
    classifier_feature_columns,
    derive_risk_labels,
    label_distribution,
)
from ml.forest.validate import pilot_case_baseline_accuracy


def _subset_classification_metrics(
    frame: pd.DataFrame,
    labels: pd.Series,
    predictions: pd.Series,
) -> dict[str, Any]:
    if frame.empty or len(labels) == 0:
        return {"n": 0, "label_distribution": {}, "metrics": classification_metrics([], [])}
    return {
        "n": int(len(frame)),
        "label_distribution": label_distribution(labels),
        "metrics": classification_metrics(list(labels), list(predictions)),
    }


def rf_geographic_breakdown(
    model: RandomForestClassifier,
    frame: pd.DataFrame,
    *,
    feature_columns: tuple[str, ...],
    config: RiskLabelConfig | None = None,
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski"),
    f1_gap_threshold: float = 0.10,
    cross_pilot_spread_threshold: float = 0.15,
    min_n: int = 30,
) -> dict[str, Any]:
    """Per-pilot RF classification performance for geographic fairness."""
    if frame.empty:
        return {"overall": _subset_classification_metrics(frame, pd.Series(dtype=int), pd.Series(dtype=int)), "by_pilot": {}, "flags": []}

    labels = derive_risk_labels(frame, config=config)
    missing = [c for c in feature_columns if c not in frame.columns]
    if missing:
        raise ValueError(
            "RF fairness predict requires training feature_columns in order; "
            f"missing: {', '.join(missing)}",
        )
    # Exact training column order — do not re-filter/reorder (train/serve skew).
    predictions = pd.Series(
        model.predict(frame[list(feature_columns)].values),
        index=frame.index,
    )

    overall = {
        "n": int(len(frame)),
        "macro_f1": classification_metrics(list(labels), list(predictions)).get("macro_f1"),
        "label_distribution": label_distribution(labels),
        "baseline_accuracy": pilot_case_baseline_accuracy(frame, labels),
    }

    by_pilot: dict[str, dict[str, Any]] = {}
    for pilot in pilot_cases:
        mask = frame["pilot_case"] == pilot
        subset = frame[mask]
        if subset.empty:
            by_pilot[pilot] = {"n": 0, "note": "insufficient_n"}
            continue
        sub_labels = labels[mask]
        sub_preds = predictions[mask]
        sub_metrics = classification_metrics(list(sub_labels), list(sub_preds))
        by_pilot[pilot] = {
            "n": int(mask.sum()),
            "macro_f1": sub_metrics.get("macro_f1"),
            "label_distribution": label_distribution(sub_labels),
            "baseline_accuracy": pilot_case_baseline_accuracy(subset, sub_labels),
        }

    flags: list[str] = []
    overall_f1 = overall.get("macro_f1")
    for pilot, stats in by_pilot.items():
        pilot_f1 = stats.get("macro_f1")
        if overall_f1 is not None and pilot_f1 is not None:
            gap = abs(overall_f1 - pilot_f1)
            if gap > f1_gap_threshold:
                flags.append(
                    f"Geographic disparity: {pilot} macro_f1={pilot_f1:.3f} "
                    f"vs overall={overall_f1:.3f} (gap={gap:.3f})"
                )
        if stats.get("n", 0) < min_n and stats.get("n", 0) > 0:
            flags.append(f"Small subgroup: {pilot} n={stats['n']} < {min_n}")

    pilots_with_data = [p for p, s in by_pilot.items() if s.get("n", 0) >= min_n]
    if len(pilots_with_data) >= 2:
        f1_values = [by_pilot[p]["macro_f1"] for p in pilots_with_data if by_pilot[p].get("macro_f1") is not None]
        if f1_values:
            max_f1 = max(f1_values)
            min_f1 = min(f1_values)
            if max_f1 > 0 and (max_f1 - min_f1) / max_f1 > cross_pilot_spread_threshold:
                flags.append(
                    f"Cross-pilot F1 range {min_f1:.3f}–{max_f1:.3f} "
                    f"({(max_f1 - min_f1) / max_f1:.1%} relative spread)"
                )

    return {"overall": overall, "by_pilot": by_pilot, "flags": flags}


def rf_demographic_breakdown(
    model: RandomForestClassifier,
    frame: pd.DataFrame,
    *,
    feature_columns: tuple[str, ...],
    config: RiskLabelConfig | None = None,
    elderly_thresholds: tuple[float, ...] = (0.18, 0.22),
    children_thresholds: tuple[float, ...] = (0.15, 0.18),
    min_n: int = 30,
) -> dict[str, Any]:
    """RF performance sliced by Eurostat aggregate bins (no individual profiling)."""
    if frame.empty:
        return {"elderly": {}, "children": {}, "flags": []}

    labels = derive_risk_labels(frame, config=config)
    missing = [c for c in feature_columns if c not in frame.columns]
    if missing:
        raise ValueError(
            "RF fairness predict requires training feature_columns in order; "
            f"missing: {', '.join(missing)}",
        )
    predictions = pd.Series(
        model.predict(frame[list(feature_columns)].values),
        index=frame.index,
    )

    result: dict[str, Any] = {"elderly": {}, "children": {}, "flags": []}

    for col_name, thresholds in [
        ("eurostat_elderly_share", elderly_thresholds),
        ("eurostat_children_share", children_thresholds),
    ]:
        bin_results: dict[str, dict[str, Any]] = {}
        if col_name not in frame.columns:
            result[col_name.split("_")[1]] = {}
            continue

        bin_edges = sorted(set([-float("inf")] + list(thresholds) + [float("inf")]))
        bin_labels_names: list[str] = []
        for i in range(len(bin_edges) - 1):
            lo = bin_edges[i]
            hi = bin_edges[i + 1]
            if lo == -float("inf"):
                bin_labels_names.append(f"<{hi}")
            elif hi == float("inf"):
                bin_labels_names.append(f">={lo}")
            else:
                bin_labels_names.append(f"{lo}-{hi}")

        frame_copy = frame.copy()
        frame_copy["_demo_bin"] = pd.cut(
            frame_copy[col_name],
            bins=bin_edges,
            labels=bin_labels_names,
            include_lowest=True,
            right=False,
        )

        for bin_name in bin_labels_names:
            mask = frame_copy["_demo_bin"] == bin_name
            n = int(mask.sum())
            if n < min_n:
                bin_results[bin_name] = {"n": n, "note": "insufficient_n"}
                continue
            sub_labels = labels[mask]
            sub_preds = predictions[mask]
            sub_metrics = classification_metrics(list(sub_labels), list(sub_preds))
            bin_results[bin_name] = {
                "n": n,
                "macro_f1": sub_metrics.get("macro_f1"),
                "label_distribution": label_distribution(sub_labels),
            }

        short_key = "elderly" if "elderly" in col_name else "children"
        result[short_key] = bin_results

        all_f1 = [
            v["macro_f1"]
            for v in bin_results.values()
            if isinstance(v, dict) and v.get("macro_f1") is not None and v.get("n", 0) >= min_n
        ]
        if len(all_f1) >= 2:
            spread = max(all_f1) - min(all_f1)
            if spread > 0.10:
                result["flags"].append(
                    f"{short_key} share F1 spread {spread:.3f} across {len(all_f1)} bins"
                )

    return result


def lstm_geographic_breakdown(
    evaluation_report: dict[str, Any],
    *,
    error_ratio_threshold: float = 1.5,
) -> dict[str, Any]:
    """Build LSTM fairness section from evaluation_report ``by_pilot`` metrics."""
    by_pilot_raw = evaluation_report.get("by_pilot") or {}
    if not by_pilot_raw and "splits" in evaluation_report:
        # Prefer test-split by_pilot when evaluate_lstm nested it.
        test = (evaluation_report.get("splits") or {}).get("test") or {}
        by_pilot_raw = test.get("by_pilot") or evaluation_report.get("by_pilot") or {}

    by_pilot: dict[str, dict[str, Any]] = {}
    for pilot, stats in by_pilot_raw.items():
        if not isinstance(stats, dict):
            continue
        metrics = stats.get("metrics") if isinstance(stats.get("metrics"), dict) else stats
        overall = metrics.get("overall") if isinstance(metrics.get("overall"), dict) else metrics
        by_pilot[str(pilot)] = {
            "n": int(stats.get("n") or stats.get("n_samples") or 0),
            "rmse": overall.get("rmse") if isinstance(overall, dict) else stats.get("rmse"),
            "mae": overall.get("mae") if isinstance(overall, dict) else stats.get("mae"),
        }

    flags: list[str] = []
    rmse_values = [
        (pilot, stats["rmse"])
        for pilot, stats in by_pilot.items()
        if stats.get("rmse") is not None and stats.get("n", 0) > 0
    ]
    if len(rmse_values) >= 2:
        max_pilot, max_rmse = max(rmse_values, key=lambda item: float(item[1]))
        min_pilot, min_rmse = min(rmse_values, key=lambda item: float(item[1]))
        if min_rmse and float(min_rmse) > 0:
            ratio = float(max_rmse) / float(min_rmse)
            if ratio > error_ratio_threshold:
                flags.append(
                    f"LSTM geographic error ratio {max_pilot}/{min_pilot}="
                    f"{ratio:.2f} exceeds threshold {error_ratio_threshold:g}",
                )

    return {
        "status": "ok" if by_pilot else "skipped",
        "reason": None if by_pilot else "no by_pilot metrics in evaluation report",
        "by_pilot": by_pilot,
        "error_ratio_threshold": error_ratio_threshold,
        "flags": flags,
    }
