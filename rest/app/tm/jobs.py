"""Twin Manager job queue handlers wrapping product /api/jobs."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from adapter import TmContext, TwinError

from app.routers import jobs as jobs_mod
from app.tm.deps import query_int, query_str, require_admin, require_user, tm_session
from app.tm_normalize import (
    dump,
    to_tm_job,
    to_tm_job_action,
    to_tm_job_result,
    to_tm_worker_status,
)


def _raise_from_http(exc: HTTPException) -> None:
    detail = exc.detail
    message = detail if isinstance(detail, str) else str(detail)
    raise TwinError(exc.status_code, "jobs_error", message) from exc


def _parse_job_id(job_id: str) -> int:
    try:
        return int(job_id)
    except ValueError as exc:
        raise TwinError(422, "invalid_job_id", "job_id must be an integer") from exc


class Jobs:
    async def worker_status(self, ctx: TmContext) -> dict[str, Any]:
        user = require_admin(ctx)
        try:
            raw = await jobs_mod.get_worker_status(_user=user)
        except HTTPException as exc:
            _raise_from_http(exc)
        return to_tm_worker_status(dump(raw))

    async def list(self, ctx: TmContext) -> dict[str, Any]:
        user = require_admin(ctx)
        try:
            async with tm_session() as session:
                raw = await jobs_mod.list_jobs(
                    _user=user,
                    session=session,
                    status_filter=query_str(ctx, "status"),
                    task=query_str(ctx, "task"),
                    queue=query_str(ctx, "queue"),
                    limit=query_int(ctx, "limit", 50, ge=1, le=500),
                )
        except HTTPException as exc:
            _raise_from_http(exc)
        payload = dump(raw)
        jobs = payload.get("jobs") if isinstance(payload, dict) else None
        if not isinstance(jobs, list):
            jobs = []
        items = [to_tm_job(dump(job)) for job in jobs]
        total = payload.get("total", len(items)) if isinstance(payload, dict) else len(items)
        return {"items": items, "total": total}

    async def get(self, ctx: TmContext, job_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        jid = _parse_job_id(job_id)
        try:
            async with tm_session() as session:
                raw = await jobs_mod.get_job(job_id=jid, _user=user, session=session)
        except HTTPException as exc:
            _raise_from_http(exc)
        return to_tm_job(dump(raw), detail=True)

    async def result(self, ctx: TmContext, job_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        jid = _parse_job_id(job_id)
        try:
            raw = await jobs_mod.get_job_result(job_id=jid, _user=user)
        except HTTPException as exc:
            _raise_from_http(exc)
        return to_tm_job_result(dump(raw))

    async def cancel(self, ctx: TmContext, job_id: str) -> dict[str, Any]:
        user = require_admin(ctx)
        jid = _parse_job_id(job_id)
        try:
            raw = await jobs_mod.cancel_job(job_id=jid, _user=user)
        except HTTPException as exc:
            _raise_from_http(exc)
        return to_tm_job_action(dump(raw))

    async def retry(self, ctx: TmContext, job_id: str) -> dict[str, Any]:
        user = require_admin(ctx)
        jid = _parse_job_id(job_id)
        try:
            raw = await jobs_mod.retry_job(job_id=jid, _user=user)
        except HTTPException as exc:
            _raise_from_http(exc)
        return to_tm_job_action(dump(raw))
