from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.job_timing import JobTimingRow, compute_job_duration_seconds


def test_duration_running_job() -> None:
    start = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    now = start + timedelta(seconds=90)
    timing = JobTimingRow(queued_at=start - timedelta(minutes=2), started_at=start, finished_at=None)
    seconds = compute_job_duration_seconds(
        status="doing",
        scheduled_at=None,
        timing=timing,
        now=now,
    )
    assert seconds == 90.0


def test_duration_finished_job() -> None:
    start = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    end = start + timedelta(minutes=5)
    timing = JobTimingRow(queued_at=start - timedelta(minutes=1), started_at=start, finished_at=end)
    seconds = compute_job_duration_seconds(
        status="succeeded",
        scheduled_at=None,
        timing=timing,
        now=end,
    )
    assert seconds == 300.0


def test_duration_queued_job() -> None:
    queued = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    now = queued + timedelta(seconds=42)
    timing = JobTimingRow(queued_at=queued, started_at=None, finished_at=None)
    seconds = compute_job_duration_seconds(
        status="todo",
        scheduled_at=None,
        timing=timing,
        now=now,
    )
    assert seconds == 42.0