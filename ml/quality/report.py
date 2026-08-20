"""Quality verification report generation and artifact output."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ml.ops.lineage import git_commit
from ml.quality.gates import GateResult


def build_quality_report(
    *,
    model_name: str,
    model_dir: Path,
    passed: bool,
    gate_results: tuple[GateResult, ...],
    metrics: dict[str, Any],
    evaluation: dict[str, Any] | None = None,
    fairness: dict[str, Any] | None = None,
    eea_validation: dict[str, Any] | None = None,
    promotion: dict[str, Any] | None = None,
    flags: list[str] | None = None,
    limitations: list[str] | None = None,
) -> dict[str, Any]:
    failed = [result.as_dict() for result in gate_results if not result.passed]
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "git_commit": git_commit(),
        "model_name": model_name,
        "model_dir": str(model_dir),
        "passed": passed,
        "gates": {
            "results": [result.as_dict() for result in gate_results],
            "failed": failed,
            "n_failed": len(failed),
        },
        "metrics_summary": metrics,
        "evaluation": evaluation or {},
        "fairness": fairness or {},
        "eea_validation": eea_validation or {},
        "promotion": promotion or {},
        "flags": flags or [],
        "limitations": limitations or [],
    }


def write_quality_report(report: dict[str, Any], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "quality_report.json"
    md_path = output_dir / "quality_report.md"
    text = json.dumps(report, indent=2, default=str)
    json_path.write_text(text, encoding="utf-8")
    md_path.write_text(quality_report_to_markdown(report), encoding="utf-8")
    latest_dir = output_dir.parent
    latest_dir.mkdir(parents=True, exist_ok=True)
    (latest_dir / "quality_report_latest.json").write_text(text, encoding="utf-8")
    return json_path


def quality_report_to_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Model Quality Verification Report")
    lines.append("")
    lines.append(f"**Generated:** {report.get('generated_at', 'N/A')}")
    lines.append(f"**Git commit:** {report.get('git_commit', 'N/A') or 'N/A'}")
    lines.append(f"**Model:** {report.get('model_name', 'N/A')}")
    lines.append(f"**Passed:** {report.get('passed', False)}")
    lines.append("")

    gates = report.get("gates", {})
    failed = gates.get("failed", [])
    if failed:
        lines.append("## Failed Gates")
        for gate in failed:
            lines.append(f"- **{gate.get('name')}**: {gate.get('detail')}")
        lines.append("")

    results = gates.get("results", [])
    if results:
        lines.append("## Gate Results")
        for gate in results:
            status = "pass" if gate.get("passed") else "FAIL"
            lines.append(f"- [{status}] **{gate.get('name')}**: {gate.get('detail')}")
        lines.append("")

    evaluation = report.get("evaluation", {})
    splits = evaluation.get("splits", {})
    if splits:
        lines.append("## Evaluation Splits")
        for split_name, split_data in splits.items():
            metrics = split_data.get("metrics", {})
            rows = split_data.get("rows", split_data.get("n_samples", 0))
            accuracy = metrics.get("accuracy")
            macro_f1 = metrics.get("macro_f1")
            extra = ""
            if accuracy is not None or macro_f1 is not None:
                extra = f", accuracy={accuracy}, macro_f1={macro_f1}"
            lines.append(f"- **{split_name}**: rows={rows}{extra}")
        lines.append("")

    fairness = report.get("fairness", {})
    if fairness:
        lines.append("## Fairness")
        if fairness.get("status") == "skipped":
            lines.append(f"**Status:** skipped — {fairness.get('reason', 'N/A')}")
        else:
            lines.append(f"**Flags:** {fairness.get('n_flags', 0)}")
            if fairness.get("report_path"):
                lines.append(f"**Report:** {fairness['report_path']}")
        lines.append("")

    eea = report.get("eea_validation", {})
    if eea:
        lines.append("## EEA validation")
        if eea.get("status") == "skipped":
            lines.append(f"**Status:** skipped — {eea.get('reason', 'N/A')}")
        else:
            lines.append(f"**Pairs:** {eea.get('n_pairs', 'N/A')}")
            if eea.get("report_path"):
                lines.append(f"**Report:** {eea['report_path']}")
            if eea.get("note"):
                lines.append(f"**Note:** {eea['note']}")
        lines.append("")

    promotion = report.get("promotion", {})
    if promotion:
        lines.append("## Promotion")
        if promotion.get("attempted"):
            lines.append("**Attempted:** yes")
            lines.append(f"**Succeeded:** {promotion.get('succeeded', False)}")
            if promotion.get("detail"):
                lines.append(f"**Detail:** {promotion['detail']}")
        else:
            lines.append("**Attempted:** no")
        lines.append("")

    flags = report.get("flags", [])
    if flags:
        lines.append("## Flags")
        for flag in flags:
            lines.append(f"- {flag}")
        lines.append("")

    limits = report.get("limitations", [])
    if limits:
        lines.append("## Limitations")
        for item in limits:
            lines.append(f"- {item}")
        lines.append("")

    return "\n".join(lines)
