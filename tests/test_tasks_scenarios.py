"""Tests for Procrastinate-backed scenario task execution."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.dependencies.roles import RequireAuthenticated
from app.main import app
from ml.whatif.runs import ScenarioRun
from tests.test_api import _override_user


def _mock_job_context(*, job_id: int = 1) -> MagicMock:
    context = MagicMock()
    context.job.id = job_id
    return context


def _make_running_run(*, run_id: str = "task-run-1", name: str = "Traffic -10%") -> ScenarioRun:
    run = ScenarioRun.start(
        scenario_name=name,
        scenario_definition={
            "name": name,
            "description": "Test",
            "interventions": [{"type": "traffic_reduction", "params": {"percent": 10}}],
            "pilot_cases": ["nestos"],
            "forecast_horizons_hours": [48],
            "history_days": 90,
        },
    )
    run.run_id = run_id
    run.status = "running"
    return run


def test_async_route_defers_via_procrastinate() -> None:
    """POST /run without sync=true should call execute_scenario_run.defer_async."""
    app.dependency_overrides[RequireAuthenticated] = _override_user("researcher")
    try:
        with (
            patch("app.routers.scenarios._start_scenario_run") as mock_start,
            patch("app.routers.scenarios.execute_scenario_run") as mock_task,
        ):
            run = _make_running_run()
            mock_start.return_value = (MagicMock(), run)
            mock_task.defer_async = AsyncMock()

            client = TestClient(app)
            response = client.post(
                "/api/ml/scenarios/run",
                json={
                    "scenario": {
                        "name": "Async defer test",
                        "interventions": [
                            {"type": "traffic_reduction", "params": {"percent": 10}},
                        ],
                    },
                },
            )

        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "running"
        assert payload["finished_at"] is None
        mock_task.defer_async.assert_called_once_with(run_id=run.run_id)
    finally:
        app.dependency_overrides.clear()


def test_execute_scenario_run_task_invokes_pipeline() -> None:
    """The task function should load the run, reconstruct config, and call the pipeline."""
    from tasks.scenarios import execute_scenario_run

    run = _make_running_run()

    with (
        patch("tasks.scenarios.raise_if_aborted"),
        patch("tasks.scenarios.get_scenario_run", return_value=run),
        patch("tasks.scenarios.run_scenario_pipeline") as mock_pipeline,
    ):
        mock_pipeline.return_value = MagicMock(run=run)

        execute_scenario_run(_mock_job_context(), run_id=run.run_id)

        mock_pipeline.assert_called_once()
        call_args = mock_pipeline.call_args
        config = call_args[0][0]
        assert config.scenario.name == "Traffic -10%"
        assert call_args[1]["existing_run"].run_id == run.run_id


def test_execute_scenario_run_task_skips_non_running() -> None:
    """Task should skip runs that are no longer 'running'."""
    from tasks.scenarios import execute_scenario_run

    run = _make_running_run()
    run.status = "success"

    with (
        patch("tasks.scenarios.raise_if_aborted"),
        patch("tasks.scenarios.get_scenario_run", return_value=run),
        patch("tasks.scenarios.run_scenario_pipeline") as mock_pipeline,
    ):
        execute_scenario_run(_mock_job_context(), run_id=run.run_id)
        mock_pipeline.assert_not_called()


def test_execute_scenario_run_task_handles_missing_run() -> None:
    """Task should handle missing runs gracefully."""
    from tasks.scenarios import execute_scenario_run

    with (
        patch("tasks.scenarios.raise_if_aborted"),
        patch("tasks.scenarios.get_scenario_run", return_value=None),
        patch("tasks.scenarios.run_scenario_pipeline") as mock_pipeline,
    ):
        execute_scenario_run(_mock_job_context(), run_id="nonexistent-run-id")
        mock_pipeline.assert_not_called()


def test_execute_scenario_run_task_marks_failure() -> None:
    """Task should mark the run as failed and persist on pipeline error."""
    from tasks.scenarios import execute_scenario_run

    run = _make_running_run()

    with (
        patch("tasks.scenarios.raise_if_aborted"),
        patch("tasks.scenarios.get_scenario_run", return_value=run),
        patch("tasks.scenarios.run_scenario_pipeline", side_effect=RuntimeError("boom")),
        patch("tasks.scenarios.persist_scenario_run") as mock_persist,
    ):
        execute_scenario_run(_mock_job_context(), run_id=run.run_id)

        assert run.status == "failed"
        assert any("Worker error" in e for e in run.errors)
        mock_persist.assert_called_once_with(run)


@pytest.mark.asyncio
async def test_defer_and_worker_processes_job(monkeypatch: pytest.MonkeyPatch) -> None:
    """Defer a scenario job and run the worker once against an in-memory connector."""
    import asyncio

    import tasks.app as tasks_app
    from procrastinate.testing import InMemoryConnector
    from tasks.scenarios import execute_scenario_run, scenarios_bp

    from vendor.jobs.factory import create_app

    connector = InMemoryConnector()
    tasks_app._app = create_app(
        blueprints=[(scenarios_bp, "scenarios")],
        connector=connector,
    )
    run = _make_running_run(run_id="worker-run-1")

    with (
        patch("tasks.scenarios.get_scenario_run", return_value=run),
        patch("tasks.scenarios.run_scenario_pipeline") as mock_pipeline,
    ):
        mock_pipeline.return_value = MagicMock(run=run)
        app = tasks_app.get_app()
        async with app.open_async():
            await execute_scenario_run.defer_async(run_id=run.run_id)

        worker_task = asyncio.create_task(
            app.run_worker_async(install_signal_handlers=False, wait=False),
        )
        await asyncio.wait_for(worker_task, timeout=1.0)

    mock_pipeline.assert_called_once()
