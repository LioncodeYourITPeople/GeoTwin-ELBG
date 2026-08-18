"""ML jobs, inference, and model registry."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from adapter import TmContext, TwinError

from app.routers import ml as ml_mod
from app.schemas.ml import (
    BuildDatasetRequest,
    InferenceRunRequest,
    LstmPathsRequest,
    LstmTuneRequest,
    PromoteModelRequest,
    RandomForestPathsRequest,
    ScoreRandomForestRequest,
    TrainLstmRequest,
    TrainRandomForestRequest,
)
from app.tm.deps import body_dict, query_int, require_admin, require_user
from app.tm_normalize import dump, pick

_INFERENCE_JOB_IDS = frozenset({"run-inference", "inference-forecast", "inference-score"})


class TmMlJobRunBody(BaseModel):
    params: dict[str, Any] = Field(default_factory=dict)
    pilotCases: list[str] | None = None
    pilot_cases: list[str] | None = None


class Ml:
    async def list_jobs(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        product = await ml_mod.list_ml_jobs(_user=user)
        return {"items": [dump(job) for job in product.jobs]}

    async def run_job(self, ctx: TmContext, job_id: str) -> dict[str, Any]:
        user = require_admin(ctx)
        known = {job.id for job in (await ml_mod.list_ml_jobs(_user=user)).jobs}
        if job_id not in known:
            raise TwinError(404, "not_found", f"Unknown job: {job_id}")

        parsed = TmMlJobRunBody.model_validate(ctx.body or {})
        params = dict(parsed.params or {})
        pilots = parsed.pilotCases or parsed.pilot_cases
        if pilots:
            params.setdefault("pilot_cases", pilots)

        result: Any
        if job_id == "build-dataset":
            result = await ml_mod.build_dataset(
                request=BuildDatasetRequest(**params), _user=user
            )
        elif job_id == "train-lstm":
            result = await ml_mod.train_lstm_model(
                request=TrainLstmRequest(**params), _user=user
            )
        elif job_id == "tune-lstm":
            result = await ml_mod.tune_lstm_model(
                request=LstmTuneRequest(**params), _user=user
            )
        elif job_id == "evaluate-lstm":
            result = await ml_mod.evaluate_lstm_model(
                request=LstmPathsRequest(**params), _user=user
            )
        elif job_id == "backtest-lstm":
            result = await ml_mod.backtest_lstm_model(
                request=LstmPathsRequest(**params), _user=user
            )
        elif job_id == "train-random-forest":
            result = await ml_mod.train_random_forest_model(
                request=TrainRandomForestRequest(**params),
                _user=user,
            )
        elif job_id == "evaluate-random-forest":
            result = await ml_mod.evaluate_random_forest_model(
                request=RandomForestPathsRequest(**params),
                _user=user,
            )
        elif job_id == "score-random-forest":
            result = await ml_mod.score_random_forest_model(
                request=ScoreRandomForestRequest(**params),
                _user=user,
            )
        elif job_id == "run-inference":
            result = await ml_mod.run_inference(
                request=InferenceRunRequest(**params), _user=user
            )
        elif job_id == "inference-forecast":
            result = await ml_mod.run_inference_forecast(
                request=InferenceRunRequest(**params), _user=user
            )
        elif job_id == "inference-score":
            result = await ml_mod.run_inference_score(
                request=InferenceRunRequest(**params), _user=user
            )
        else:
            raise TwinError(404, "not_found", f"Unknown job: {job_id}")

        raw = dump(result)
        run_id = pick(raw, "run_id", "runId")
        return {
            "accepted": True,
            "jobId": job_id,
            "runId": run_id,
            "status": pick(raw, "status", default="ok"),
            **raw,
        }

    async def list_runs(self, ctx: TmContext, job_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        known = {job.id for job in (await ml_mod.list_ml_jobs(_user=user)).jobs}
        if job_id not in known:
            raise TwinError(404, "not_found", f"Unknown job: {job_id}")

        limit = query_int(ctx, "limit", 50, ge=1, le=200)
        items: list[dict[str, Any]] = []
        if job_id in _INFERENCE_JOB_IDS:
            product = await ml_mod.list_inference_run_history(_user=user, limit=limit)
            for run in product.runs:
                raw = dump(run)
                items.append(
                    {
                        "runId": pick(raw, "run_id", "runId"),
                        "jobId": job_id,
                        "status": pick(raw, "status"),
                        "startedAt": pick(raw, "started_at", "startedAt"),
                        "finishedAt": pick(raw, "finished_at", "finishedAt"),
                        **raw,
                    }
                )
        else:
            product = await ml_mod.list_ml_runs(_user=user, experiment=None, limit=limit)
            for run in product.runs:
                raw = dump(run)
                items.append(
                    {
                        "runId": pick(raw, "id", "run_id", "runId"),
                        "jobId": job_id,
                        "status": pick(raw, "status"),
                        "startedAt": pick(raw, "created_at", "startedAt", "started_at"),
                        "finishedAt": pick(raw, "ended_at", "finishedAt", "finished_at"),
                        **raw,
                    }
                )
        return {"items": items}

    async def get_run(self, ctx: TmContext, job_id: str, run_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        known = {job.id for job in (await ml_mod.list_ml_jobs(_user=user)).jobs}
        if job_id not in known:
            raise TwinError(404, "not_found", f"Unknown job: {job_id}")

        if job_id in _INFERENCE_JOB_IDS:
            try:
                detail = await ml_mod.get_inference_run_detail(run_id=run_id, _user=user)
            except Exception as exc:
                raise TwinError(404, "not_found", "Run not found") from exc
            raw = dump(detail)
            return {
                "runId": pick(raw, "run_id", "runId"),
                "jobId": job_id,
                "status": pick(raw, "status"),
                "startedAt": pick(raw, "started_at", "startedAt"),
                "finishedAt": pick(raw, "finished_at", "finishedAt"),
                "message": None,
                "metrics": pick(raw, "metrics", default={}),
                **raw,
            }

        product = await ml_mod.list_ml_runs(_user=user, experiment=None, limit=500)
        for run in product.runs:
            raw = dump(run)
            if pick(raw, "id", "run_id", "runId") == run_id:
                return {
                    "runId": run_id,
                    "jobId": job_id,
                    "status": pick(raw, "status"),
                    "startedAt": pick(raw, "created_at", "startedAt"),
                    "finishedAt": pick(raw, "ended_at", "finishedAt"),
                    "message": None,
                    "metrics": {},
                    **raw,
                }
        raise TwinError(404, "not_found", "Run not found")

    async def model_versions(self, ctx: TmContext, name: str) -> dict[str, Any]:
        user = require_user(ctx)
        limit = query_int(ctx, "limit", 100, ge=1)
        product = await ml_mod.list_model_registry_versions(
            model_name=name, _user=user, limit=limit
        )
        raw = dump(product)
        items = []
        for ver in raw.get("versions") or []:
            if not isinstance(ver, dict):
                ver = dump(ver)
            items.append(
                {
                    "version": pick(ver, "version"),
                    "stage": pick(ver, "stage"),
                    "runId": pick(ver, "run_id", "runId"),
                    "createdAt": pick(ver, "created_at", "createdAt"),
                    "metrics": pick(ver, "metrics_summary", "metrics", default={}),
                    **ver,
                }
            )
        return {"modelName": name, "items": items, **raw}

    async def promote_version(self, ctx: TmContext, name: str, version: str) -> dict[str, Any]:
        user = require_admin(ctx)
        try:
            v = int(version)
        except ValueError as exc:
            raise TwinError(422, "invalid_path", "Invalid model version") from exc
        request = PromoteModelRequest.model_validate(ctx.body or {})
        product = await ml_mod.promote_model_registry_version(
            model_name=name,
            version=v,
            request=request,
            user=user,
        )
        raw = dump(product)
        return {
            "modelName": pick(raw, "model_name", "modelName", default=name),
            "version": pick(raw, "version", default=v),
            "stage": pick(raw, "stage"),
            "status": pick(raw, "status", default="completed"),
            **raw,
        }

    async def run_inference(self, ctx: TmContext) -> dict[str, Any]:
        user = require_admin(ctx)
        body = body_dict(ctx)
        params = {
            "mode": body.get("mode", "full"),
            "publish": body.get("publish", False),
            "check_alerts": body.get("check_alerts", body.get("checkAlerts", True)),
            "pilot_cases": body.get("pilot_cases")
            or body.get("pilotCases")
            or ["nestos", "sandanski"],
        }
        for key in ("lstm_model_dir", "rf_model_dir", "dataset_dir"):
            if key in body:
                params[key] = body[key]
            parts = key.split("_")
            camel_key = parts[0] + "".join(p.title() for p in parts[1:])
            if camel_key in body:
                params[key] = body[camel_key]
        product = await ml_mod.run_inference(
            request=InferenceRunRequest(**params), _user=user
        )
        raw = dump(product)
        return {
            "runId": pick(raw, "run_id", "runId"),
            "mode": pick(raw, "mode"),
            "status": pick(raw, "status"),
            "startedAt": pick(raw, "started_at", "startedAt"),
            "finishedAt": pick(raw, "finished_at", "finishedAt"),
            "errors": pick(raw, "errors", default=[]),
            "warnings": pick(raw, "warnings", default=[]),
            **raw,
        }

    async def inference_status(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        product = await ml_mod.get_inference_status(_user=user)
        raw = dump(product)
        models = {
            "lstm": bool(raw.get("lstm_model_available")),
            "randomForest": bool(raw.get("rf_model_available")),
        }
        aggregate = "ok" if any(models.values()) else "degraded"
        latest = raw.get("latest_run")
        if isinstance(latest, dict):
            latest = {
                "runId": pick(latest, "run_id", "runId"),
                "status": pick(latest, "status"),
                "finishedAt": pick(latest, "finished_at", "finishedAt"),
                **latest,
            }
        return {
            "status": aggregate,
            "modelsAvailable": models,
            "latestRun": latest,
            **raw,
        }
