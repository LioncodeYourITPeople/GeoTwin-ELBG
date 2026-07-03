"""Export helpers for what-if scenario runs."""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime
from html import escape
from typing import Any

from ml.whatif.compare import compare_scenario_runs
from ml.whatif.runs import ScenarioRun, get_scenario_run


def _impact_rows(run: ScenarioRun) -> list[dict[str, Any]]:
    return list(run.impacts or [])


def run_to_csv(run: ScenarioRun) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["GeoTwin what-if scenario export"])
    writer.writerow(["Run ID", run.run_id])
    writer.writerow(["Scenario", run.scenario_name])
    writer.writerow(["Status", run.status])
    writer.writerow(["Started at", run.started_at.isoformat()])
    writer.writerow(
        ["Finished at", run.finished_at.isoformat() if run.finished_at else ""],
    )
    writer.writerow(["Model versions", json.dumps(run.model_versions)])
    writer.writerow(["Warnings", "; ".join(getattr(run, "warnings", []) or [])])
    writer.writerow([])

    definition = run.scenario_definition or {}
    writer.writerow(["Scenario definition"])
    writer.writerow(["Name", definition.get("name", run.scenario_name)])
    writer.writerow(["Description", definition.get("description", "")])
    interventions = definition.get("interventions") or []
    for index, item in enumerate(interventions, start=1):
        writer.writerow(
            [
                f"Intervention {index}",
                item.get("type", ""),
                json.dumps(item.get("params") or {}),
            ],
        )
    writer.writerow([])

    writer.writerow(
        [
            "Pilot",
            "Horizon (h)",
            "Baseline PM2.5",
            "Scenario PM2.5",
            "Delta PM2.5",
            "Delta PM2.5 %",
            "Baseline NO2",
            "Scenario NO2",
            "Delta NO2",
            "Delta NO2 %",
            "Baseline risk",
            "Scenario risk",
            "Trend",
        ],
    )
    for row in _impact_rows(run):
        writer.writerow(
            [
                row.get("pilot_case", ""),
                row.get("horizon_hours", ""),
                row.get("baseline_pm25", ""),
                row.get("scenario_pm25", ""),
                row.get("delta_pm25", ""),
                row.get("delta_pm25_pct", ""),
                row.get("baseline_no2", ""),
                row.get("scenario_no2", ""),
                row.get("delta_no2", ""),
                row.get("delta_no2_pct", ""),
                row.get("baseline_risk_level", ""),
                row.get("scenario_risk_level", ""),
                row.get("trend", ""),
            ],
        )
    return buffer.getvalue().encode("utf-8")


def run_to_json(run: ScenarioRun) -> bytes:
    payload = run.to_dict()
    warnings = getattr(run, "warnings", None)
    if warnings:
        payload["warnings"] = warnings
    return json.dumps(payload, indent=2).encode("utf-8")


def comparison_to_csv(
    baseline_run_id: str,
    scenario_run_ids: tuple[str, ...],
) -> bytes:
    comparison = compare_scenario_runs(baseline_run_id, scenario_run_ids)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["GeoTwin scenario comparison export"])
    writer.writerow(["Generated at", datetime.now(UTC).isoformat()])
    writer.writerow(["Baseline run", comparison.baseline_run_id])
    writer.writerow(["Baseline scenario", comparison.baseline_scenario_name])
    writer.writerow([])

    writer.writerow(
        [
            "Rank",
            "Run ID",
            "Scenario",
            "Avg delta PM2.5",
            "Avg delta NO2",
            "Improved",
            "Worsened",
        ],
    )
    for index, run_id in enumerate(comparison.ranked_by_pm25_improvement, start=1):
        entry = next((item for item in comparison.entries if item.run_id == run_id), None)
        if entry is None:
            continue
        writer.writerow(
            [
                index,
                entry.run_id,
                entry.scenario_name,
                entry.avg_delta_pm25 if entry.avg_delta_pm25 is not None else "",
                entry.avg_delta_no2 if entry.avg_delta_no2 is not None else "",
                entry.improved_count,
                entry.worsened_count,
            ],
        )
    writer.writerow([])

    writer.writerow(
        [
            "Scenario",
            "Pilot",
            "Horizon (h)",
            "Delta PM2.5",
            "Delta NO2",
            "Trend",
        ],
    )
    for entry in comparison.entries:
        for impact in entry.impacts:
            writer.writerow(
                [
                    entry.scenario_name,
                    impact.get("pilot_case", ""),
                    impact.get("horizon_hours", ""),
                    impact.get("delta_pm25", ""),
                    impact.get("delta_no2", ""),
                    impact.get("trend", ""),
                ],
            )
    return buffer.getvalue().encode("utf-8")


def _format_metric(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def run_to_brief_html(run: ScenarioRun) -> str:
    definition = run.scenario_definition or {}
    interventions = definition.get("interventions") or []
    impact_rows = _impact_rows(run)

    intervention_items = "".join(
        f"<li><strong>{escape(str(item.get('type', '')))}</strong> "
        f"{escape(json.dumps(item.get('params') or {}))}</li>"
        for item in interventions
    )
    impact_table_rows = "".join(
        f"<tr>"
        f"<td>{escape(str(row.get('pilot_case', '')))}</td>"
        f"<td>{escape(str(row.get('horizon_hours', '')))}h</td>"
        f"<td>{_format_metric(row.get('baseline_pm25'))}</td>"
        f"<td>{_format_metric(row.get('scenario_pm25'))}</td>"
        f"<td>{_format_metric(row.get('delta_pm25'))}</td>"
        f"<td>{_format_metric(row.get('baseline_no2'))}</td>"
        f"<td>{_format_metric(row.get('scenario_no2'))}</td>"
        f"<td>{_format_metric(row.get('delta_no2'))}</td>"
        f"<td>{escape(str(row.get('trend', '')))}</td>"
        f"</tr>"
        for row in impact_rows
    )

    warnings = getattr(run, "warnings", None) or []
    warning_block = (
        f"<p><strong>Warnings:</strong> {escape('; '.join(warnings))}</p>"
        if warnings
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{escape(run.scenario_name)} — Decision brief</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 2rem; color: #111; }}
    h1 {{ margin-bottom: 0.25rem; }}
    .meta {{ color: #555; font-size: 0.9rem; margin-bottom: 1.5rem; }}
    table {{ border-collapse: collapse; width: 100%; font-size: 0.85rem; }}
    th, td {{ border: 1px solid #ccc; padding: 0.4rem 0.6rem; text-align: left; }}
    th {{ background: #f4f4f4; }}
    @media print {{
      body {{ margin: 1rem; }}
      .no-print {{ display: none; }}
    }}
  </style>
</head>
<body>
  <h1>{escape(run.scenario_name)}</h1>
  <p class="meta">
    Run {escape(run.run_id)} · Status {escape(run.status)} ·
    {escape(run.started_at.isoformat())}
  </p>
  <h2>Executive summary</h2>
  <p>{escape(str(definition.get('description', '')))}</p>
  {warning_block}
  <h2>Interventions</h2>
  <ul>{intervention_items or '<li>No interventions recorded.</li>'}</ul>
  <h2>Model versions</h2>
  <pre>{escape(json.dumps(run.model_versions, indent=2))}</pre>
  <h2>Impact summary</h2>
  <table>
    <thead>
      <tr>
        <th>Pilot</th><th>Horizon</th>
        <th>Baseline PM2.5</th><th>Scenario PM2.5</th><th>Δ PM2.5</th>
        <th>Baseline NO2</th><th>Scenario NO2</th><th>Δ NO2</th><th>Trend</th>
      </tr>
    </thead>
    <tbody>{impact_table_rows}</tbody>
  </table>
  <p class="no-print" style="margin-top:2rem;color:#666;">
    Statistical estimates from Service 1 models — not physics-based simulations.
  </p>
</body>
</html>"""


def load_run_or_raise(run_id: str) -> ScenarioRun:
    run = get_scenario_run(run_id)
    if run is None:
        raise FileNotFoundError(f"Scenario run not found: {run_id}")
    return run
