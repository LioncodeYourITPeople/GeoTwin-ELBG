"""Tests for the portable jobs factory and GeoTwin app wiring."""

from __future__ import annotations

from typing import Iterator

import procrastinate
import pytest
from procrastinate.testing import InMemoryConnector

from vendor.jobs.factory import create_app


@pytest.fixture(autouse=True)
def reset_tasks_app_singleton() -> Iterator[None]:
    import tasks.app as tasks_app

    previous = tasks_app._app
    tasks_app._app = None
    yield
    tasks_app._app = previous


def test_create_app_registers_blueprint_tasks() -> None:
    blueprint = procrastinate.Blueprint()

    @blueprint.task
    def sample_task(value: int) -> int:
        return value

    app = create_app(
        blueprints=[(blueprint, "samples")],
        connector=InMemoryConnector(),
    )

    task_names = [name for name in app.tasks if "sample_task" in name]
    assert len(task_names) == 1
    assert task_names[0].startswith("samples:")
    assert task_names[0].endswith("sample_task")


def test_create_app_passes_import_paths() -> None:
    app = create_app(
        connector=InMemoryConnector(),
        import_paths=["tasks.scenarios"],
    )
    assert app.import_paths == ["tasks.scenarios"]


def test_get_app_registers_scenario_task(monkeypatch: pytest.MonkeyPatch) -> None:
    import vendor.jobs.factory as factory_mod
    import tasks.app as tasks_app

    real_create_app = factory_mod.create_app

    def _create_app(**kwargs: object) -> procrastinate.App:
        kwargs.setdefault("connector", InMemoryConnector())
        return real_create_app(**kwargs)

    monkeypatch.setattr(factory_mod, "create_app", _create_app)

    app = tasks_app.get_app()
    assert any(name.endswith("execute_scenario_run") for name in app.tasks)


@pytest.mark.asyncio
async def test_defer_scenario_task_via_get_app(monkeypatch: pytest.MonkeyPatch) -> None:
    import vendor.jobs.factory as factory_mod
    import tasks.app as tasks_app
    from tasks.scenarios import execute_scenario_run

    real_create_app = factory_mod.create_app

    def _create_app(**kwargs: object) -> procrastinate.App:
        kwargs.setdefault("connector", InMemoryConnector())
        return real_create_app(**kwargs)

    monkeypatch.setattr(factory_mod, "create_app", _create_app)

    app = tasks_app.get_app()
    async with app.open_async():
        job_id = await execute_scenario_run.defer_async(run_id="factory-test-run")
    assert job_id == 1


def test_worker_status_when_not_running(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBS_STATE_DIR", str(tmp_path))
    from geotwin_paths import relative_path
    from vendor.jobs.daemon import worker_status

    status = worker_status()
    assert status["running"] is False
    assert status["pid"] is None
    assert relative_path(status["log_file"]) == "jobs.log"
