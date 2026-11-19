"""Worker backup task behavior (mocked subprocess)."""

from __future__ import annotations

from dataclasses import dataclass
from unittest.mock import MagicMock, patch

import pytest
from procrastinate.exceptions import JobAborted

from backup.service import BackupRunResult, RestoreRunResult
from tasks.backup import run_backup, run_restore


@dataclass
class _FakeJob:
    id: int


def test_run_backup_saves_result() -> None:
    context = MagicMock()
    context.job = _FakeJob(id=1)
    result = BackupRunResult(ok=True, target="geotwin", created=["geotwin/x.dump"], output="ok")

    with patch("tasks.backup.raise_if_aborted"):
        with patch("backup.service.run_backup_target", return_value=result):
            with patch("tasks.backup.save_job_result") as save:
                run_backup(context, "geotwin")
                save.assert_called_once()
                assert save.call_args[0][1]["created"] == ["geotwin/x.dump"]


def test_run_restore_propagates_abort() -> None:
    context = MagicMock()
    context.job = _FakeJob(id=2)

    with patch("tasks.backup.raise_if_aborted", side_effect=JobAborted):
        with pytest.raises(JobAborted):
            run_restore(context, {"backup_id": "geotwin/a.dump", "service": "postgres"})


def test_run_restore_success() -> None:
    context = MagicMock()
    context.job = _FakeJob(id=3)
    result = RestoreRunResult(
        ok=True,
        backup_id="geotwin/a.dump",
        service="postgres",
        output="done",
    )

    with patch("tasks.backup.raise_if_aborted"):
        with patch("backup.service.run_restore", return_value=result):
            with patch("tasks.backup.save_job_result") as save:
                run_restore(context, {"backup_id": "geotwin/a.dump", "service": "postgres"})
                save.assert_called_once()
                assert save.call_args[0][1]["service"] == "postgres"