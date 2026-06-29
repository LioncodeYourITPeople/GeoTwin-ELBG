"""Tests for scenario run comparison."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from geotwin_paths import scenario_runs_dir
from ml.whatif.compare import compare_scenario_runs
from ml.whatif.errors import ScenarioNotFoundError
from ml.whatif.runs import ScenarioRun, save_run_artifact


def _impact(delta_pm25: float, trend: str = "improved") -> dict:
    return {
        "pilot_case": "nestos",
        "horizon_hours": 48,
        "baseline_pm25": 40.0,
        "scenario_pm25": 40.0 + delta_pm25,
        "delta_pm25": delta_pm25,
        "delta_pm25_pct": None,
        "baseline_no2": 30.0,
        "scenario_no2": 30.0,
        "delta_no2": 0.0,
        "delta_no2_pct": None,
        "baseline_risk_level": "moderate",
        "scenario_risk_level": "low",
        "risk_level_change": "decreased",
        "trend": trend,
    }


def _write_run(
    root: Path,
    *,
    run_id: str,
    name: str,
    impacts: list[dict],
) -> ScenarioRun:
    run = ScenarioRun(
        run_id=run_id,
        scenario_name=name,
        scenario_definition={"name": name, "interventions": []},
        started_at=datetime(2025, 6, 1, tzinfo=UTC),
        finished_at=datetime(2025, 6, 1, tzinfo=UTC),
        status="success",
        impacts=impacts,
    )
    save_run_artifact(run, root=root)
    return run


@pytest.fixture
def scenario_runs_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / ".geotwin"
    monkeypatch.setattr("ml.whatif.runs.scenario_runs_dir", lambda r=None: scenario_runs_dir(root))
    return root


def test_compare_scenario_runs_ranks_by_pm25_improvement(scenario_runs_root: Path) -> None:
    baseline = _write_run(
        scenario_runs_root,
        run_id="baseline-id",
        name="baseline",
        impacts=[_impact(0.0, "unchanged")],
    )
    mild = _write_run(
        scenario_runs_root,
        run_id="mild-id",
        name="mild reduction",
        impacts=[_impact(-2.0)],
    )
    strong = _write_run(
        scenario_runs_root,
        run_id="strong-id",
        name="strong reduction",
        impacts=[_impact(-8.0)],
    )

    comparison = compare_scenario_runs(
        baseline.run_id,
        (mild.run_id, strong.run_id),
    )
    assert comparison.baseline_scenario_name == "baseline"
    assert comparison.ranked_by_pm25_improvement[0] == strong.run_id
    assert comparison.ranked_by_pm25_improvement[1] == mild.run_id
    by_id = {entry.run_id: entry for entry in comparison.entries}
    assert by_id[strong.run_id].avg_delta_pm25 == -8.0
    assert by_id[mild.run_id].avg_delta_pm25 == -2.0


def test_compare_scenario_runs_missing_run(scenario_runs_root: Path) -> None:
    baseline = _write_run(
        scenario_runs_root,
        run_id="baseline-id",
        name="baseline",
        impacts=[_impact(0.0, "unchanged")],
    )
    with pytest.raises(ScenarioNotFoundError):
        compare_scenario_runs(baseline.run_id, ("missing-id",))
