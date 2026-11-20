"""REST API for Procrastinate job queue management."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from db.session import get_async_session
from geotwin_paths import relative_path
from vendor.jobs.daemon import worker_status as _raw_worker_status
from tasks.app import get_app
from tasks.domain import mark_domain_cancelled, mark_domain_retry, resolve_job_result
from app.job_timing import (
    JobTimingRow,
    compute_job_duration_seconds,
    fetch_job_timings,
)

from app.dependencies.roles import RequireAdmin, RequireAuthenticated
from app.schemas.jobs import (
    JobActionResponse,
    JobDetailResponse,
    JobItemResponse,
    JobListResponse,
    JobResultResponse,
    WorkerLogResponse,
    WorkerStatusResponse,
)
from app.worker_logs import read_job_log_tail, read_worker_log_tail

router = APIRouter(prefix="/jobs", tags=["jobs"])

_TERMINAL = frozenset({"succeeded", "failed", "cancelled", "aborted"})


def worker_status() -> dict[str, Any]:
    raw = _raw_worker_status()
    return {
        **raw,
        "log_file": relative_path(raw["log_file"]),
        "state_dir": relative_path(raw["state_dir"]),
    }


def _job_to_item(
    job: Any,
    *,
    timing: JobTimingRow | None = None,
    now: datetime | None = None,
) -> JobItemResponse:
    status = str(job.status or "")
    scheduled_at = job.scheduled_at
    duration = compute_job_duration_seconds(
        status=status,
        scheduled_at=scheduled_at,
        timing=timing,
        now=now,
    )
    finished_at = timing.finished_at if timing else None
    if status == "doing":
        finished_at = None
    return JobItemResponse(
        id=int(job.id),
        status=status,
        task_name=str(job.task_name),
        queue=str(job.queue),
        priority=int(job.priority or 0),
        attempts=int(job.attempts or 0),
        scheduled_at=scheduled_at,
        queued_at=timing.queued_at if timing else None,
        started_at=timing.started_at if timing else None,
        finished_at=finished_at,
        duration_seconds=duration,
        abort_requested=bool(job.abort_requested),
        args=dict(job.task_kwargs or {}),
        lock=job.lock,
        queueing_lock=job.queueing_lock,
    )


async def _items_with_timing(
    session: AsyncSession,
    jobs: list[Any],
) -> list[JobItemResponse]:
    now = datetime.now(UTC)
    timings = await fetch_job_timings(session, [int(j.id) for j in jobs if j.id is not None])
    return [
        _job_to_item(job, timing=timings.get(int(job.id)), now=now)
        for job in jobs
        if job.id is not None
    ]


def _result_ref(task_name: str, args: dict[str, Any], job_id: int) -> str | None:
    if task_name.endswith("execute_scenario_run") and args.get("run_id"):
        return f"scenario:{args['run_id']}"
    if task_name.endswith("execute_sensitivity_study") and args.get("study_id"):
        return f"sensitivity:{args['study_id']}"
    if task_name.endswith("execute_inference_run") and args.get("run_id"):
        return f"inference:{args['run_id']}"
    return f"job-result:{job_id}"


@router.get("/worker", response_model=WorkerStatusResponse)
async def get_worker_status(
    _user: Annotated[User, Depends(RequireAdmin)],
) -> WorkerStatusResponse:
    return WorkerStatusResponse(**worker_status())


@router.get("/worker/logs", response_model=WorkerLogResponse)
async def get_worker_logs(
    _user: Annotated[User, Depends(RequireAdmin)],
    lines: int = Query(default=300, ge=1, le=500),
) -> WorkerLogResponse:
    log_file, tail, truncated = read_worker_log_tail(max_lines=lines)
    return WorkerLogResponse(log_file=log_file, lines=tail, truncated=truncated)


@router.get("", response_model=JobListResponse)
async def list_jobs(
    _user: Annotated[User, Depends(RequireAdmin)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
    status_filter: str | None = Query(default=None, alias="status"),
    task: str | None = Query(default=None),
    queue: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
) -> JobListResponse:
    app = get_app()
    jobs = list(
        await app.job_manager.list_jobs_async(
            status=status_filter,
            task=task,
            queue=queue,
        )
    )
    # Newest first (higher id)
    jobs.sort(key=lambda j: int(j.id or 0), reverse=True)
    trimmed = jobs[:limit]
    items = await _items_with_timing(session, trimmed)
    return JobListResponse(
        jobs=items,
        total=len(jobs),
    )


@router.get("/{job_id}", response_model=JobDetailResponse)
async def get_job(
    job_id: int,
    _user: Annotated[User, Depends(RequireAuthenticated)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> JobDetailResponse:
    app = get_app()
    jobs = list(await app.job_manager.list_jobs_async(id=job_id))
    if not jobs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    job = jobs[0]
    items = await _items_with_timing(session, [job])
    item = items[0]
    result = None
    if item.status in _TERMINAL:
        result = resolve_job_result(item.task_name, item.args, job_id)
    return JobDetailResponse(
        **item.model_dump(),
        result_available=result is not None,
        result_ref=_result_ref(item.task_name, item.args, job_id),
    )


@router.get("/{job_id}/logs", response_model=WorkerLogResponse)
async def get_job_logs(
    job_id: int,
    _user: Annotated[User, Depends(RequireAdmin)],
    lines: int = Query(default=200, ge=1, le=500),
) -> WorkerLogResponse:
    app = get_app()
    jobs = list(await app.job_manager.list_jobs_async(id=job_id))
    if not jobs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    log_file, tail, truncated = read_job_log_tail(job_id, return_lines=lines)
    return WorkerLogResponse(log_file=log_file, lines=tail, truncated=truncated)


@router.get("/{job_id}/result", response_model=JobResultResponse)
async def get_job_result(
    job_id: int,
    _user: Annotated[User, Depends(RequireAuthenticated)],
) -> JobResultResponse:
    app = get_app()
    jobs = list(await app.job_manager.list_jobs_async(id=job_id))
    if not jobs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    job = jobs[0]
    item = _job_to_item(job)
    result = resolve_job_result(item.task_name, item.args, job_id)
    return JobResultResponse(
        job_id=job_id,
        task_name=item.task_name,
        status=item.status,
        result=result,
    )


@router.post("/{job_id}/cancel", response_model=JobActionResponse)
async def cancel_job(
    job_id: int,
    _user: Annotated[User, Depends(RequireAdmin)],
) -> JobActionResponse:
    app = get_app()
    jobs = list(await app.job_manager.list_jobs_async(id=job_id))
    if not jobs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    job = jobs[0]
    item = _job_to_item(job)
    ok = await app.job_manager.cancel_job_by_id_async(job_id, abort=True)
    if ok:
        mark_domain_cancelled(item.task_name, item.args)
    jobs_after = list(await app.job_manager.list_jobs_async(id=job_id))
    new_status = str(jobs_after[0].status) if jobs_after else item.status
    return JobActionResponse(
        job_id=job_id,
        ok=ok,
        status=new_status,
        detail=None if ok else "Job could not be cancelled (missing or not cancellable)",
    )


@router.post("/{job_id}/retry", response_model=JobActionResponse)
async def retry_job(
    job_id: int,
    _user: Annotated[User, Depends(RequireAdmin)],
) -> JobActionResponse:
    app = get_app()
    jobs = list(await app.job_manager.list_jobs_async(id=job_id))
    if not jobs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    job = jobs[0]
    item = _job_to_item(job)
    if item.status not in {"failed", "cancelled", "aborted"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot retry job in status {item.status!r}",
        )
    mark_domain_retry(item.task_name, item.args)
    await app.job_manager.retry_job_by_id_async(job_id, retry_at=datetime.now(UTC))
    jobs_after = list(await app.job_manager.list_jobs_async(id=job_id))
    new_status = str(jobs_after[0].status) if jobs_after else "todo"
    return JobActionResponse(job_id=job_id, ok=True, status=new_status)
