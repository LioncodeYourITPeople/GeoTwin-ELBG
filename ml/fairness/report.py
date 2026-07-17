"""Fairness report generation and artifact output."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ml.ops.lineage import git_commit


def _collect_flags(obj: Any) -> list[str]:
    """Recursively collect ``flags`` lists from nested dicts."""
    flags: list[str] = []
    if isinstance(obj, dict):
        if "flags" in obj and isinstance(obj["flags"], list):
            flags.extend(obj["flags"])
        for value in obj.values():
            if isinstance(value, dict):
                flags.extend(_collect_flags(value))
    return flags


def build_fairness_report(
    *,
    geo_rf: dict[str, Any] | None = None,
    demo_rf: dict[str, Any] | None = None,
    demo_risk_rates: dict[str, Any] | None = None,
    vulnerability: dict[str, Any] | None = None,
    lstm: dict[str, Any] | None = None,
    limitations: list[str] | None = None,
) -> dict[str, Any]:
    all_flags: list[str] = []
    for block in [geo_rf, demo_rf, demo_risk_rates, vulnerability, lstm]:
        all_flags.extend(_collect_flags(block))

    models_section: dict[str, Any] = {}
    if geo_rf is not None or demo_rf is not None:
        rf_block: dict[str, Any] = {}
        if geo_rf is not None:
            rf_block["by_pilot"] = geo_rf.get("by_pilot", {})
            rf_block["overall"] = geo_rf.get("overall", {})
        if demo_rf is not None:
            rf_block["by_demo_bin"] = demo_rf
        rf_block["flags"] = [
            f for f in all_flags if "F1" in f or "macro_f1" in f or "geographic" in f.lower()
        ]
        models_section["random_forest_risk"] = rf_block

    if lstm is not None:
        models_section["lstm_forecast"] = lstm
    elif "lstm_forecast" not in models_section:
        models_section["lstm_forecast"] = {
            "status": "skipped",
            "reason": "no evaluation artifacts",
            "by_pilot": {},
        }

    report: dict[str, Any] = {
        "generated_at": datetime.now(UTC).isoformat(),
        "git_commit": git_commit(),
        "scope": ["geographic", "demographic_context", "vulnerability_coverage"],
        "models": models_section,
        "demographic_risk_rates": demo_risk_rates or {},
        "vulnerability_coverage": vulnerability or {},
        "flags": all_flags,
        "limitations": limitations or [],
    }
    return report


def write_fairness_report(
    report: dict[str, Any],
    output_dir: Path,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "fairness_report.json"
    latest_path = output_dir / "fairness_report_latest.json"
    text = json.dumps(report, indent=2, default=str)
    json_path.write_text(text, encoding="utf-8")
    latest_path.write_text(text, encoding="utf-8")
    return json_path


def fairness_report_to_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Fairness Assessment Report")
    lines.append("")
    lines.append(f"**Generated:** {report.get('generated_at', 'N/A')}")
    lines.append(f"**Git commit:** {report.get('git_commit', 'N/A') or 'N/A'}")
    lines.append("")

    flags = report.get("flags", [])
    if flags:
        lines.append("## Flags")
        for f in flags:
            lines.append(f"- {f}")
        lines.append("")

    geo = report.get("models", {}).get("random_forest_risk", {})
    if geo.get("by_pilot"):
        lines.append("## Geographic Performance (Random Forest)")
        overall = geo.get("overall", {})
        lines.append(f"**Overall macro F1:** {overall.get('macro_f1', 'N/A')}")
        lines.append("")
        for pilot, stats in geo["by_pilot"].items():
            n = stats.get("n", 0)
            f1 = stats.get("macro_f1", "N/A")
            lines.append(f"- **{pilot}**: n={n}, macro_f1={f1}")
        lines.append("")

    lstm = report.get("models", {}).get("lstm_forecast", {})
    if lstm.get("status") == "skipped":
        lines.append("## LSTM Forecast")
        lines.append(f"**Status:** skipped — {lstm.get('reason', 'no artifacts')}")
        lines.append("")
    elif lstm.get("by_pilot"):
        lines.append("## LSTM Forecast")
        for pilot, stats in lstm["by_pilot"].items():
            lines.append(f"- **{pilot}**: {stats}")
        lines.append("")

    demo = report.get("demographic_risk_rates", {})
    for dim in ["elderly", "children"]:
        dim_data = demo.get(dim, {})
        bins = dim_data.get("bins", {})
        if bins:
            lines.append(f"## {dim.title()} Share Risk Rates")
            for bin_name, stats in bins.items():
                n = stats.get("n", 0)
                hr = stats.get("high_risk_share", "N/A")
                lines.append(f"- **{bin_name}**: n={n}, high_risk_share={hr}")
            lines.append("")

    vuln = report.get("vulnerability_coverage", {})
    if vuln.get("by_pilot"):
        lines.append("## Vulnerability Coverage")
        for pilot, stats in vuln["by_pilot"].items():
            lines.append(
                f"- **{pilot}**: {stats['covered']}/{stats['total']} "
                f"({stats['coverage_rate']:.0%})"
            )
        lines.append("")

    limits = report.get("limitations", [])
    if limits:
        lines.append("## Limitations")
        for lim in limits:
            lines.append(f"- {lim}")
        lines.append("")

    return "\n".join(lines)
