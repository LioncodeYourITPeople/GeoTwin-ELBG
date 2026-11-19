"""Procrastinate tasks for pipelines, reports, and flow tests."""

from __future__ import annotations

import logging
from typing import Any

import procrastinate
from procrastinate.exceptions import JobAborted

from tasks.abort import asyncio_run_guarded, raise_if_aborted
from tasks.results import save_job_error, save_job_result

logger = logging.getLogger(__name__)

pipelines_bp = procrastinate.Blueprint()
reports_bp = procrastinate.Blueprint()
flow_bp = procrastinate.Blueprint()


@pipelines_bp.task(pass_context=True)
def run_pipeline_graph(context: procrastinate.JobContext, graph_name: str) -> None:
    from pipelines.run import run_graph

    assert context.job.id is not None
    job_id = context.job.id
    logger.info("Worker starting pipeline graph=%s job_id=%s", graph_name, job_id)
    try:
        raise_if_aborted(context)
        run_graph(graph_name)
        raise_if_aborted(context)
        save_job_result(
            job_id,
            {"ok": True, "graph": graph_name, "status": "completed"},
        )
        logger.info("Worker finished pipeline graph=%s", graph_name)
    except JobAborted:
        logger.info("Worker aborted pipeline graph=%s job_id=%s", graph_name, job_id)
        raise
    except Exception as exc:
        logger.exception("Worker failed pipeline graph=%s job_id=%s", graph_name, job_id)
        save_job_error(job_id, exc, extra={"graph": graph_name})
        raise


@pipelines_bp.task(pass_context=True)
def run_backfill(context: procrastinate.JobContext, payload: dict[str, Any]) -> None:
    from pipelines.backfill.response import backfill_response, parse_backfill_datetime
    from pipelines.backfill.config import BackfillConfig
    from pipelines.backfill.orchestrator import run_backfill as _run_backfill

    assert context.job.id is not None
    job_id = context.job.id
    logger.info("Worker starting backfill job_id=%s", job_id)
    try:
        raise_if_aborted(context)
        until = payload.get("until")
        end = payload.get("end")
        config = BackfillConfig.from_cli(
            until=parse_backfill_datetime(until) if until else None,
            end=parse_backfill_datetime(end) if end else None,
            sources=tuple(payload.get("sources") or ()),
            resume=bool(payload.get("resume", True)),
            build_dataset=bool(payload.get("build_dataset", False)),
            dataset_output=payload.get("dataset_output"),
        )
        result = _run_backfill(config)
        raise_if_aborted(context)
        response = backfill_response(config, result)
        save_job_result(job_id, {"ok": True, **response.model_dump(mode="json")})
        logger.info("Worker finished backfill job_id=%s", job_id)
    except JobAborted:
        logger.info("Worker aborted backfill job_id=%s", job_id)
        raise
    except Exception as exc:
        logger.exception("Worker failed backfill job_id=%s", job_id)
        save_job_error(job_id, exc, extra={"action": "backfill"})
        raise


@reports_bp.task(pass_context=True)
def generate_report(
    context: procrastinate.JobContext,
    pilot_case: str | None,
    user_sub: str,
    user_username: str,
    user_roles: list[str],
) -> None:
    from auth.models import User
    from app.municipal_reports import generate_municipal_report
    from db.session import AsyncSessionLocal

    assert context.job.id is not None
    job_id = context.job.id
    logger.info("Worker starting report generation job_id=%s", job_id)
    user = User(
        sub=user_sub,
        username=user_username,
        roles=frozenset(user_roles),
    )

    async def _run() -> dict[str, Any]:
        async with AsyncSessionLocal() as session:
            entry = await generate_municipal_report(session, user, pilot_case=pilot_case)
            return entry.model_dump(mode="json")

    try:
        raise_if_aborted(context)
        payload = asyncio_run_guarded(context, _run())
        save_job_result(job_id, {"ok": True, **payload})
        logger.info("Worker finished report generation job_id=%s", job_id)
    except JobAborted:
        logger.info("Worker aborted report generation job_id=%s", job_id)
        raise
    except Exception as exc:
        logger.exception("Worker failed report generation job_id=%s", job_id)
        save_job_error(job_id, exc, extra={"action": "generate-report"})
        raise


@flow_bp.task(pass_context=True)
def run_flow_test(context: procrastinate.JobContext) -> None:
    from broker.flow import run_data_flow_test
    from db.session import AsyncSessionLocal

    assert context.job.id is not None
    job_id = context.job.id
    logger.info("Worker starting flow-test job_id=%s", job_id)

    async def _run() -> dict[str, Any]:
        async with AsyncSessionLocal() as session:
            report = await run_data_flow_test(session)
            return report.model_dump(mode="json")

    try:
        raise_if_aborted(context)
        payload = asyncio_run_guarded(context, _run())
        save_job_result(job_id, {"ok": True, **payload})
        logger.info("Worker finished flow-test job_id=%s", job_id)
    except JobAborted:
        logger.info("Worker aborted flow-test job_id=%s", job_id)
        raise
    except Exception as exc:
        logger.exception("Worker failed flow-test job_id=%s", job_id)
        save_job_error(job_id, exc, extra={"action": "flow-test"})
        raise