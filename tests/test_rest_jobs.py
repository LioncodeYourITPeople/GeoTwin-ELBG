"""Tests for the Procrastinate job queue REST API."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.dependencies.roles import RequireAdmin
from app.main import app
from tests.test_api import _override_user


def _fake_job(
    *,
    job_id: int = 1,
    status: str = "todo",
    task_name: str = "scenarios:execute_scenario_run",
    args: dict | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=job_id,
        status=status,
        task_name=task_name,
        queue="default",
        priority=0,
        attempts=0,
        scheduled_at=None,
        abort_requested=False,
        task_kwargs=args or {"run_id": "run-1"},
        lock=None,
        queueing_lock=None,
    )


def test_jobs_list_requires_admin() -> None:
    client = TestClient(app)
    response = client.get("/api/jobs")
    assert response.status_code == 401


def test_jobs_list_and_worker_for_admin() -> None:
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    job = _fake_job()
    try:
        with (
            patch("app.routers.jobs.get_app") as mock_get_app,
            patch(
                "app.routers.jobs.worker_status",
                return_value={
                    "running": False,
                    "pid": None,
                    "log_file": "/tmp/jobs.log",
                    "state_dir": "/tmp",
                    "jobs_app": "tasks.app:app",
                },
            ),
        ):
            manager = SimpleNamespace(
                list_jobs_async=AsyncMock(return_value=[job]),
            )
            mock_get_app.return_value = SimpleNamespace(job_manager=manager)
            client = TestClient(app)
            listed = client.get("/api/jobs")
            worker = client.get("/api/jobs/worker")
        assert listed.status_code == 200
        payload = listed.json()
        assert payload["total"] == 1
        assert payload["jobs"][0]["id"] == 1
        assert payload["jobs"][0]["task_name"] == "scenarios:execute_scenario_run"
        assert worker.status_code == 200
        assert worker.json()["running"] is False
    finally:
        app.dependency_overrides.clear()


def test_jobs_cancel_and_retry() -> None:
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    todo = _fake_job(status="todo")
    cancelled_job = _fake_job(status="cancelled")
    failed = _fake_job(status="failed")
    retried = _fake_job(status="todo")
    try:
        with patch("app.routers.jobs.get_app") as mock_get_app:
            manager = SimpleNamespace(
                list_jobs_async=AsyncMock(
                    side_effect=[[todo], [cancelled_job], [failed], [retried]],
                ),
                cancel_job_by_id_async=AsyncMock(return_value=True),
                retry_job_by_id_async=AsyncMock(),
            )
            mock_get_app.return_value = SimpleNamespace(job_manager=manager)
            with patch("app.routers.jobs.mark_domain_cancelled") as mark_cancel:
                with patch("app.routers.jobs.mark_domain_retry") as mark_retry:
                    client = TestClient(app)
                    cancelled = client.post("/api/jobs/1/cancel")
                    retried_resp = client.post("/api/jobs/1/retry")
        assert cancelled.status_code == 200
        assert cancelled.json()["ok"] is True
        mark_cancel.assert_called_once()
        assert retried_resp.status_code == 200
        assert retried_resp.json()["ok"] is True
        mark_retry.assert_called_once()
        manager.retry_job_by_id_async.assert_called_once()
    finally:
        app.dependency_overrides.clear()


def test_worker_logs_requires_admin(tmp_path) -> None:
    log_path = tmp_path / "jobs.log"
    log_path.write_text("line one\nWorker starting job_id=42\nline three\n", encoding="utf-8")
    client = TestClient(app)
    assert client.get("/api/jobs/worker/logs").status_code == 401


def test_worker_and_job_logs_for_admin(tmp_path) -> None:
    log_path = tmp_path / "jobs.log"
    log_path.write_text(
        "unrelated\nWorker starting backfill job_id=7\n"
        "noise\nWorker finished job_id=99\n"
        "Worker starting pipeline graph=cams job_id=7\n",
        encoding="utf-8",
    )
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    try:
        with (
            patch(
                "app.worker_logs.worker_status",
                return_value={
                    "running": True,
                    "pid": 1234,
                    "log_file": str(log_path),
                    "state_dir": str(tmp_path),
                    "jobs_app": "tasks.app:app",
                },
            ),
            patch("app.routers.jobs.get_app") as mock_get_app,
        ):
            manager = SimpleNamespace(
                list_jobs_async=AsyncMock(return_value=[_fake_job(job_id=7)]),
            )
            mock_get_app.return_value = SimpleNamespace(job_manager=manager)
            client = TestClient(app)
            worker_logs = client.get("/api/jobs/worker/logs?lines=10")
            job_logs = client.get("/api/jobs/7/logs?lines=10")
        assert worker_logs.status_code == 200
        payload = worker_logs.json()
        assert len(payload["lines"]) >= 4
        assert job_logs.status_code == 200
        job_payload = job_logs.json()
        assert all("job_id=7" in line for line in job_payload["lines"])
        assert len(job_payload["lines"]) == 2
    finally:
        app.dependency_overrides.clear()


def test_ml_build_dataset_enqueues_by_default() -> None:
    from app.dependencies.roles import RequireAdmin as RA

    app.dependency_overrides[RA] = _override_user("admin")
    try:
        with patch("app.routers.ml.run_ml_action") as mock_task:
            mock_task.defer_async = AsyncMock(return_value=99)
            client = TestClient(app)
            response = client.post("/api/ml/datasets/build", json={})
        assert response.status_code == 200
        payload = response.json()
        assert payload["job_id"] == 99
        assert payload["status"] == "queued"
        assert payload["action"] == "build-dataset"
        mock_task.defer_async.assert_called_once()
    finally:
        app.dependency_overrides.clear()
