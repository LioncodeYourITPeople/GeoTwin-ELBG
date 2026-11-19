"""Procrastinate tasks for local backup and restore (Docker host scripts)."""

from __future__ import annotations

import logging
from typing import Any

import procrastinate
from procrastinate.exceptions import JobAborted

from tasks.abort import raise_if_aborted
from tasks.results import save_job_error, save_job_result

logger = logging.getLogger(__name__)

backup_bp = procrastinate.Blueprint()

VALID_TARGETS = frozenset({"geotwin", "scorpio", "garage", "all"})
VALID_SERVICES = frozenset({"postgres", "scorpio-db", "garage"})


@backup_bp.task(pass_context=True)
def run_backup(context: procrastinate.JobContext, target: str) -> None:
    from backup.service import run_backup_target

    assert context.job.id is not None
    job_id = context.job.id
    if target not in VALID_TARGETS:
        save_job_error(
            job_id,
            ValueError(f"Unknown backup target: {target}"),
            extra={"target": target},
        )
        raise ValueError(f"Unknown backup target: {target}")

    logger.info("Worker starting backup target=%s job_id=%s", target, job_id)

    def on_step() -> None:
        raise_if_aborted(context)

    try:
        raise_if_aborted(context)
        result = run_backup_target(target, on_step=on_step if target == "all" else None)
        raise_if_aborted(context)
        save_job_result(
            job_id,
            {
                "ok": True,
                "target": result.target,
                "created": result.created,
                "output_tail": result.output[-4000:] if result.output else "",
            },
        )
        logger.info("Worker finished backup target=%s job_id=%s", target, job_id)
    except JobAborted:
        logger.info("Worker aborted backup target=%s job_id=%s", target, job_id)
        raise
    except Exception as exc:
        logger.exception("Worker failed backup target=%s job_id=%s", target, job_id)
        save_job_error(job_id, exc, extra={"target": target})
        raise


@backup_bp.task(pass_context=True)
def run_restore(context: procrastinate.JobContext, payload: dict[str, Any]) -> None:
    from backup.service import run_restore as _run_restore

    assert context.job.id is not None
    job_id = context.job.id
    backup_id = str(payload.get("backup_id") or "")
    service = str(payload.get("service") or "")
    if service not in VALID_SERVICES:
        save_job_error(job_id, ValueError(f"Unknown restore service: {service}"), extra=payload)
        raise ValueError(f"Unknown restore service: {service}")

    logger.info(
        "Worker starting restore service=%s backup_id=%s job_id=%s",
        service,
        backup_id,
        job_id,
    )

    try:
        raise_if_aborted(context)
        result = _run_restore(backup_id, service, on_step=lambda: raise_if_aborted(context))
        raise_if_aborted(context)
        save_job_result(
            job_id,
            {
                "ok": True,
                "backup_id": result.backup_id,
                "service": result.service,
                "output_tail": result.output[-4000:] if result.output else "",
            },
        )
        logger.info("Worker finished restore job_id=%s", job_id)
    except JobAborted:
        logger.info("Worker aborted restore job_id=%s", job_id)
        raise
    except Exception as exc:
        logger.exception("Worker failed restore job_id=%s", job_id)
        save_job_error(job_id, exc, extra={"backup_id": backup_id, "service": service})
        raise