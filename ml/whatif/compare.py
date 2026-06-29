"""Compare multiple scenario run results."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ml.whatif.errors import ScenarioNotFoundError
from ml.whatif.runs import ScenarioRun, get_scenario_run


@dataclass
class ScenarioComparisonEntry:
    run_id: str
    scenario_name: str
    status: str
    avg_delta_pm25: float | None
    avg_delta_no2: float | None
    improved_count: int
    worsened_count: int
    impacts: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class ScenarioComparison:
    baseline_run_id: str
    baseline_scenario_name: str
    entries: list[ScenarioComparisonEntry] = field(default_factory=list)
    ranked_by_pm25_improvement: list[str] = field(default_factory=list)


def _avg_delta(impacts: list[dict[str, Any]], field_name: str) -> float | None:
    values = [item[field_name] for item in impacts if item.get(field_name) is not None]
    if not values:
        return None
    return float(sum(values) / len(values))


def _trend_counts(impacts: list[dict[str, Any]]) -> tuple[int, int]:
    improved = sum(1 for item in impacts if item.get("trend") == "improved")
    worsened = sum(1 for item in impacts if item.get("trend") == "worsened")
    return improved, worsened


def _entry_from_run(run: ScenarioRun) -> ScenarioComparisonEntry:
    improved, worsened = _trend_counts(run.impacts)
    return ScenarioComparisonEntry(
        run_id=run.run_id,
        scenario_name=run.scenario_name,
        status=run.status,
        avg_delta_pm25=_avg_delta(run.impacts, "delta_pm25"),
        avg_delta_no2=_avg_delta(run.impacts, "delta_no2"),
        improved_count=improved,
        worsened_count=worsened,
        impacts=run.impacts,
    )


def compare_scenario_runs(
    baseline_run_id: str,
    scenario_run_ids: tuple[str, ...],
) -> ScenarioComparison:
    """Compare scenario runs side-by-side, ranked by largest PM2.5 improvement."""
    baseline = get_scenario_run(baseline_run_id)
    if baseline is None:
        raise ScenarioNotFoundError(f"Baseline scenario run not found: {baseline_run_id}")

    entries: list[ScenarioComparisonEntry] = []
    for run_id in scenario_run_ids:
        run = get_scenario_run(run_id)
        if run is None:
            raise ScenarioNotFoundError(f"Scenario run not found: {run_id}")
        entries.append(_entry_from_run(run))

    ranked = sorted(
        entries,
        key=lambda entry: entry.avg_delta_pm25 if entry.avg_delta_pm25 is not None else 0.0,
    )
    ranked_ids = [entry.run_id for entry in ranked]

    return ScenarioComparison(
        baseline_run_id=baseline_run_id,
        baseline_scenario_name=baseline.scenario_name,
        entries=entries,
        ranked_by_pm25_improvement=ranked_ids,
    )
