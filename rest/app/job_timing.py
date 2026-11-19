"""Timing metadata from ``procrastinate_events`` for job queue UI."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class JobTimingRow:
    queued_at: datetime | None
    started_at: datetime | None
    finished_at: datetime | None


async def fetch_job_timings(
    session: AsyncSession,
    job_ids: list[int],
) -> dict[int, JobTimingRow]:
    if not job_ids:
        return {}
    result = await session.execute(
        text(
            """
            SELECT
              job_id,
              MIN(at) FILTER (WHERE type = 'deferred') AS queued_at,
              MAX(at) FILTER (WHERE type = 'started') AS started_at,
              MAX(at) FILTER (
                WHERE type IN ('succeeded', 'failed', 'cancelled', 'aborted')
              ) AS finished_at
            FROM procrastinate_events
            WHERE job_id = ANY(:job_ids)
            GROUP BY job_id
            """
        ),
        {"job_ids": job_ids},
    )
    rows: dict[int, JobTimingRow] = {}
    for row in result.mappings():
        job_id = int(row["job_id"])
        rows[job_id] = JobTimingRow(
            queued_at=row["queued_at"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
        )
    return rows


def compute_job_duration_seconds(
    *,
    status: str,
    scheduled_at: datetime | None,
    timing: JobTimingRow | None,
    now: datetime | None = None,
) -> float | None:
    """Return run time, queue wait, or total elapsed depending on job status."""
    clock = now or datetime.now(UTC)
    if timing is None:
        timing = JobTimingRow(None, None, None)

    if timing.started_at is not None:
        start = _aware(timing.started_at)
        if timing.finished_at is not None:
            return max(0.0, (_aware(timing.finished_at) - start).total_seconds())
        if status == "doing":
            return max(0.0, (_aware(clock) - start).total_seconds())

    if status == "todo":
        anchor = scheduled_at or timing.queued_at
        if anchor is not None:
            return max(0.0, (_aware(clock) - _aware(anchor)).total_seconds())

    if timing.finished_at is not None and timing.queued_at is not None:
        return max(
            0.0,
            (_aware(timing.finished_at) - _aware(timing.queued_at)).total_seconds(),
        )
    return None


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)