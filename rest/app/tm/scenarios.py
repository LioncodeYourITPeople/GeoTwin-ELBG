"""What-if scenario runs."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import BackgroundTasks

from adapter import TmContext

from app.routers import scenarios as scenarios_mod
from app.schemas.scenarios import ScenarioCompareRequest, ScenarioRunRequest
from app.tm.deps import body_dict, query_int, query_str, require_user
from app.tm_normalize import dump, pick, to_tm_scenario_run


class Scenarios:
    async def readiness(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        product = await scenarios_mod.get_scenario_readiness(_user=user)
        raw = dump(product)
        return {
            "ready": bool(raw.get("ready")),
            "checks": {
                "dataset": bool(raw.get("dataset_ready")),
                "lstm": bool(raw.get("lstm_ready")),
                "randomForest": bool(raw.get("random_forest_ready")),
            },
            "detail": raw.get("message"),
            **raw,
        }

    async def run(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        body = body_dict(ctx)
        scenario = body.get("scenario") or {}
        if isinstance(scenario, dict):
            interventions = []
            for item in scenario.get("interventions") or []:
                if not isinstance(item, dict):
                    continue
                remapped: dict[str, Any] = {
                    "type": item.get("type"),
                    "pilot_cases": item.get("pilot_cases") or item.get("pilotCases"),
                    "params": item.get("params") or {},
                }
                geometry = item.get("geometry")
                if geometry is not None:
                    remapped["geometry"] = geometry
                label = item.get("label")
                if label:
                    remapped["label"] = label
                interventions.append(remapped)
            scenario_payload = {
                "name": scenario.get("name"),
                "description": scenario.get("description") or "",
                "interventions": interventions,
            }
        else:
            scenario_payload = scenario
        request_data = {
            "scenario": scenario_payload,
            "pilot_cases": body.get("pilot_cases")
            or body.get("pilotCases")
            or ["nestos", "sandanski"],
            "forecast_horizons_hours": body.get("forecast_horizons_hours")
            or body.get("forecastHorizonsHours")
            or [48, 72],
            "lstm_model_dir": body.get("lstm_model_dir") or body.get("lstmModelDir"),
            "rf_model_dir": body.get("rf_model_dir") or body.get("rfModelDir"),
            "dataset_dir": body.get("dataset_dir") or body.get("datasetDir"),
            "history_days": body.get("history_days") or body.get("historyDays") or 90,
        }
        request = ScenarioRunRequest.model_validate(request_data)
        sync = ctx.query_bool("sync")
        background_tasks = BackgroundTasks()
        product = await scenarios_mod.run_scenario(
            request=request,
            background_tasks=background_tasks,
            _user=user,
            sync=sync,
        )
        if not sync and background_tasks.tasks:
            asyncio.create_task(background_tasks())
        return to_tm_scenario_run(dump(product))

    async def list_runs(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        limit = query_int(ctx, "limit", 20, ge=1, le=100)
        product = await scenarios_mod.list_scenario_run_history(_user=user, limit=limit)
        raw = dump(product)
        runs = raw.get("runs") or raw.get("items") or []
        items = [to_tm_scenario_run(dump(r) if not isinstance(r, dict) else r) for r in runs]
        return {"items": items}

    async def get_run(self, ctx: TmContext, run_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        product = await scenarios_mod.get_scenario_run_detail(run_id=run_id, _user=user)
        raw = dump(product)
        out = to_tm_scenario_run(raw)
        if "scenario_definition" in raw:
            out["scenarioDefinition"] = raw["scenario_definition"]
        return out

    async def compare(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        body = body_dict(ctx)
        request = ScenarioCompareRequest.model_validate(
            {
                "baseline_run_id": body.get("baseline_run_id") or body.get("baselineRunId"),
                "scenario_run_ids": body.get("scenario_run_ids")
                or body.get("scenarioRunIds")
                or [],
            }
        )
        product = await scenarios_mod.compare_scenarios(request=request, _user=user)
        raw = dump(product)
        entries = []
        for entry in raw.get("entries") or []:
            if not isinstance(entry, dict):
                entry = dump(entry)
            entries.append(
                {
                    "runId": pick(entry, "run_id", "runId"),
                    "scenarioName": pick(entry, "scenario_name", "scenarioName"),
                    "status": pick(entry, "status"),
                    "summary": {
                        "avgDeltaPm25": pick(entry, "avg_delta_pm25"),
                        "avgDeltaNo2": pick(entry, "avg_delta_no2"),
                        "improvedCount": pick(entry, "improved_count"),
                        "worsenedCount": pick(entry, "worsened_count"),
                    },
                    **entry,
                }
            )
        return {
            "baselineRunId": pick(raw, "baseline_run_id", "baselineRunId"),
            "entries": entries,
            **raw,
        }

    async def export(self, ctx: TmContext, run_id: str) -> Any:
        user = require_user(ctx)
        fmt = query_str(ctx, "format", "json") or "json"
        if fmt not in {"csv", "json"}:
            fmt = "json"
        return await scenarios_mod.export_scenario_run(
            run_id=run_id, _user=user, format=fmt  # type: ignore[arg-type]
        )
