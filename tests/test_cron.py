from __future__ import annotations

from datetime import UTC, datetime

import pytest

from cron.config import load_env_file, repo_root, runtime_env
from cron.daemon import read_pid, remove_pid, write_pid, is_running
from cron.schedules import (
    INGESTION_JOBS,
    get_job,
    is_due,
    next_run,
    validate_schedules,
)


def test_validate_schedules():
    validate_schedules()
    assert len(INGESTION_JOBS) == 16
    job_ids = {job.job_id for job in INGESTION_JOBS}
    assert {"eea-measurements", "dem"}.issubset(job_ids)


def test_municipal_reports_job_command_uses_reports_module():
    from cron.config import resolve_runtime
    from cron.daemon import IngestionScheduler
    from cron.schedules import get_job

    job = get_job("municipal-reports")
    assert job is not None
    paths = resolve_runtime()
    command = IngestionScheduler(paths)._job_command(job)
    assert command[-2:] == ["reports", "generate-all"]


def test_get_job_by_id_and_graph():
    assert get_job("cams") is not None
    assert get_job("cams").graph == "cams_air_quality"
    assert get_job("cams_air_quality") is not None
    assert get_job("cams-weather") is not None
    assert get_job("cams_weather") is not None
    assert get_job("eea-measurements") is not None
    assert get_job("eea_measurements") is not None
    assert get_job("dem") is not None
    assert get_job("dem_openeo") is not None
    assert get_job("ml-dataset") is not None
    assert get_job("missing") is None


def test_ml_job_command_uses_ml_module():
    from cron.config import resolve_runtime
    from cron.daemon import IngestionScheduler
    from cron.schedules import get_job

    job = get_job("ml-dataset")
    assert job is not None
    paths = resolve_runtime()
    command = IngestionScheduler(paths)._job_command(job)
    assert command[-4:] == ["ml", "build-dataset", "--strict", "--no-garage-limit"]


def test_ml_forecast_job_command_uses_ml_module():
    from cron.config import resolve_runtime
    from cron.daemon import IngestionScheduler
    from cron.schedules import get_job

    job = get_job("ml-forecast")
    assert job is not None
    paths = resolve_runtime()
    command = IngestionScheduler(paths)._job_command(job)
    assert command[-5:] == [
        "ml",
        "run-inference",
        "--mode",
        "full",
        "--publish",
    ]


def test_next_run_is_after_reference():
    now = datetime(2024, 6, 1, 12, 0, tzinfo=UTC)
    nxt = next_run("0 */6 * * *", after=now)
    assert nxt > now


def test_is_due_after_interval():
    schedule = "0 */6 * * *"
    last = datetime(2024, 6, 1, 0, 0, tzinfo=UTC)
    now = datetime(2024, 6, 1, 6, 0, tzinfo=UTC)
    assert is_due(schedule, now=now, last_run=last)


def test_is_not_due_without_last_run():
    now = datetime(2024, 6, 1, 6, 0, tzinfo=UTC)
    assert not is_due("0 */6 * * *", now=now, last_run=None)


def test_is_not_due_immediately_after_last_run():
    now = datetime(2024, 6, 1, 0, 5, tzinfo=UTC)
    last = datetime(2024, 6, 1, 0, 0, tzinfo=UTC)
    assert not is_due("0 */6 * * *", now=now, last_run=last)


def test_runtime_env_rewrites_docker_hostnames():
    root = repo_root()
    env = runtime_env(root)
    assert "GEOTWIN_ROOT" in env
    assert str(root) in env["PYTHONPATH"]


def test_load_env_file_ignores_comments(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nFOO=bar\n", encoding="utf-8")
    assert load_env_file(tmp_path) == {"FOO": "bar"}


def test_pid_file_roundtrip(tmp_path, monkeypatch):
    pid_path = tmp_path / "cron.pid"
    write_pid(pid_path)
    pid = read_pid(pid_path)
    assert pid == pytest.approx(__import__("os").getpid(), rel=0, abs=0)
    assert is_running(pid)
    remove_pid(pid_path)
    assert read_pid(pid_path) is None
