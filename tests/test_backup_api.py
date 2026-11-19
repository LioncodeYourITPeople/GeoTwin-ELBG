"""Tests for /api/platform/backups routes."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.dependencies.roles import RequireAdmin
from app.main import app


def _override_user(*roles: str):
    from auth.models import User

    user = User(sub="test", username="tester", roles=frozenset(roles))

    def _inner() -> User:
        return user

    return _inner


def test_backup_inventory_requires_admin() -> None:
    client = TestClient(app)
    response = client.get("/api/platform/backups")
    assert response.status_code == 401


def test_backup_run_enqueues_job() -> None:
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    with patch("app.routers.backups.list_backups", return_value=[]):
        with patch("tasks.backup.run_backup") as mock_task:
            mock_task.defer_async = AsyncMock(return_value=42)
            try:
                client = TestClient(app)
                response = client.post(
                    "/api/platform/backups/run",
                    json={"target": "geotwin"},
                )
                assert response.status_code == 200
                payload = response.json()
                assert payload["job_id"] == 42
                assert payload["task"] == "backup:run_backup"
                mock_task.defer_async.assert_awaited_once_with(target="geotwin")
            finally:
                app.dependency_overrides.clear()


def test_backup_restore_rejects_bad_phrase() -> None:
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    try:
        client = TestClient(app)
        response = client.post(
            "/api/platform/backups/restore",
            json={
                "backup_id": "geotwin/geotwin-2024.dump",
                "service": "postgres",
                "confirm": True,
                "phrase": "wrong",
            },
        )
        assert response.status_code == 400
    finally:
        app.dependency_overrides.clear()


def test_backup_restore_enqueues_after_validation() -> None:
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    from pathlib import Path

    with patch(
        "app.routers.backups.validate_restore_request",
        return_value=Path("/tmp/fake.dump"),
    ):
        with patch("tasks.backup.run_restore") as mock_task:
            mock_task.defer_async = AsyncMock(return_value=77)
            try:
                client = TestClient(app)
                response = client.post(
                    "/api/platform/backups/restore",
                    json={
                        "backup_id": "geotwin/geotwin-2024.dump",
                        "service": "postgres",
                        "confirm": True,
                        "phrase": "RESTORE GEOTWIN DB",
                    },
                )
                assert response.status_code == 200
                assert response.json()["job_id"] == 77
                mock_task.defer_async.assert_awaited_once()
            finally:
                app.dependency_overrides.clear()


def test_backup_api_disabled() -> None:
    app.dependency_overrides[RequireAdmin] = _override_user("admin")
    with patch("app.routers.backups.get_settings") as mock_settings:
        mock_settings.return_value.backup_api_enabled = False
        try:
            client = TestClient(app)
            response = client.get("/api/platform/backups")
            assert response.status_code == 503
        finally:
            app.dependency_overrides.clear()