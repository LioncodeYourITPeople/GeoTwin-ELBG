"""Job queue API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class JobEnqueueResponse(BaseModel):
    """Returned when a long-running action is deferred to the worker."""

    job_id: int
    status: Literal["queued"] = "queued"
    task: str
    action: str | None = None
    run_id: str | None = None
    study_id: str | None = None
    report_id: str | None = None


class JobItemResponse(BaseModel):
    id: int
    status: str
    task_name: str
    queue: str
    priority: int = 0
    attempts: int = 0
    scheduled_at: datetime | None = None
    queued_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_seconds: float | None = None
    abort_requested: bool = False
    args: dict[str, Any] = Field(default_factory=dict)
    lock: str | None = None
    queueing_lock: str | None = None


class JobListResponse(BaseModel):
    jobs: list[JobItemResponse]
    total: int


class JobDetailResponse(JobItemResponse):
    result_available: bool = False
    result_ref: str | None = None


class JobResultResponse(BaseModel):
    job_id: int
    task_name: str
    status: str
    result: dict[str, Any] | None = None


class JobActionResponse(BaseModel):
    job_id: int
    ok: bool
    status: str | None = None
    detail: str | None = None


class WorkerStatusResponse(BaseModel):
    running: bool
    pid: int | None = None
    log_file: str
    state_dir: str
    jobs_app: str


class WorkerLogResponse(BaseModel):
    log_file: str
    lines: list[str]
    truncated: bool = False
