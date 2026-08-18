"""NGSI-LD entities, observations, subscriptions, seed, and flow-test."""

from __future__ import annotations

from typing import Any

from adapter import JsonResult, NoContent, TmContext

from app.routers import broker as broker_mod
from app.routers import ngsi_ld as ngsi_ld_mod
from app.tm.deps import (
    body_dict,
    query_int,
    query_opt_int,
    query_str,
    require_admin,
    require_operator,
    require_user,
    tm_session,
)
from app.tm_normalize import dump, pick, to_tm_observation


class NgsiLd:
    async def list_entities(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
            entities = await broker_mod.list_entities(
                user=user,
                session=session,
                type=query_str(ctx, "type"),
                id=query_str(ctx, "id"),
                attrs=query_str(ctx, "attrs"),
                q=query_str(ctx, "q"),
                limit=query_opt_int(ctx, "limit", ge=1) or 20,
                offset=query_opt_int(ctx, "offset", ge=0),
                geometry=query_str(ctx, "geometry"),
                georel=query_str(ctx, "georel"),
                coordinates=query_str(ctx, "coordinates"),
                geoproperty=query_str(ctx, "geoproperty"),
                timerel=query_str(ctx, "timerel"),
                timeAt=query_str(ctx, "timeAt"),
                endTimeAt=query_str(ctx, "endTimeAt"),
            )
        return {"items": entities, "total": len(entities)}

    async def get_entity(self, ctx: TmContext, entity_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
            return await broker_mod.read_entity(
                entity_id=entity_id,
                user=user,
                session=session,
                type=query_str(ctx, "type"),
            )

    async def upsert_entity(self, ctx: TmContext) -> dict[str, Any]:
        user = require_operator(ctx)
        return await broker_mod.upsert_entity_route(entity=body_dict(ctx), _user=user)

    async def create_entity(self, ctx: TmContext) -> JsonResult:
        user = require_operator(ctx)
        result = await broker_mod.create_entity_route(entity=body_dict(ctx), _user=user)
        return JsonResult(result, status_code=201)

    async def patch_entity_attrs(self, ctx: TmContext, entity_id: str) -> dict[str, Any]:
        user = require_operator(ctx)
        return await broker_mod.patch_entity_attributes(
            entity_id=entity_id,
            attributes=body_dict(ctx),
            _user=user,
            type=query_str(ctx, "type"),
        )

    async def delete_entity(self, ctx: TmContext, entity_id: str) -> NoContent:
        user = require_admin(ctx)
        await broker_mod.remove_entity(
            entity_id=entity_id,
            _user=user,
            type=query_str(ctx, "type"),
        )
        return NoContent()

    async def historization(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        product = await ngsi_ld_mod.read_historization_status(_user=user)
        raw = dump(product)
        components = [raw.get("timescale"), raw.get("postgis")]
        if any(c in {"unavailable", "error"} for c in components if isinstance(c, str)):
            aggregate = "error"
        elif any(c in {"degraded", "not_configured"} for c in components if isinstance(c, str)):
            aggregate = "degraded"
        else:
            aggregate = "ok"
        return {"status": aggregate, **raw}

    async def list_subscriptions(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        subs = await broker_mod.list_subscriptions(
            _user=user,
            limit=query_opt_int(ctx, "limit", ge=1) or 20,
            offset=query_opt_int(ctx, "offset", ge=0),
        )
        return {"items": subs, "total": len(subs)}

    async def create_subscription(self, ctx: TmContext) -> JsonResult:
        user = require_operator(ctx)
        result = await broker_mod.create_subscription_route(
            subscription=body_dict(ctx),
            _user=user,
        )
        return JsonResult(result, status_code=201)

    async def delete_subscription(self, ctx: TmContext, subscription_id: str) -> NoContent:
        user = require_admin(ctx)
        await broker_mod.remove_subscription(subscription_id=subscription_id, _user=user)
        return NoContent()

    async def bootstrap_subscriptions(self, ctx: TmContext) -> dict[str, Any]:
        user = require_admin(ctx)
        product = await ngsi_ld_mod.bootstrap_subscriptions(_user=user)
        raw = dump(product)
        return {
            "registered": raw.get("registered", 0),
            "callbackUrl": raw.get("callback_url") or raw.get("callbackUrl"),
            **raw,
        }

    async def observations(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        limit = query_int(ctx, "limit", 50, ge=1, le=500)
        offset = query_int(ctx, "offset", 0, ge=0)
        async with tm_session() as session:
            product = await ngsi_ld_mod.read_observations(
                user=user,
                session=session,
                entity_type=query_str(ctx, "type"),
                pilot_case=query_str(ctx, "pilotCase"),
                since=query_str(ctx, "from"),
                until=query_str(ctx, "to"),
                limit=limit,
                offset=offset,
            )
        raw = dump(product)
        items = [
            to_tm_observation(dump(item) if not isinstance(item, dict) else item)
            for item in (raw.get("items") or [])
        ]
        return {
            "items": items,
            "total": raw.get("total", len(items)),
            "limit": raw.get("limit", limit),
            "offset": raw.get("offset", offset),
        }

    async def observations_summary(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
            product = await ngsi_ld_mod.read_observations_summary(user=user, session=session)
        raw = dump(product)
        by_type = []
        for row in raw.get("by_type") or []:
            if not isinstance(row, dict):
                row = dump(row)
            by_type.append(
                {
                    "entityType": pick(row, "entity_type", "entityType"),
                    "count": pick(row, "count"),
                    "latestObservedAt": pick(row, "latest_observed_at", "latestObservedAt"),
                    **row,
                }
            )
        return {
            "total": raw.get("total", 0),
            "byType": by_type,
            "pilotCases": raw.get("pilot_cases") or raw.get("pilotCases") or [],
            **raw,
        }

    async def seed(self, ctx: TmContext) -> dict[str, Any]:
        user = require_operator(ctx)
        product = await ngsi_ld_mod.seed_entities(_user=user)
        raw = dump(product)
        return {
            "seeded": raw.get("seeded", 0),
            "entityIds": raw.get("entity_ids") or raw.get("entityIds") or [],
            **raw,
        }

    async def flow_test(self, ctx: TmContext) -> dict[str, Any]:
        user = require_admin(ctx)
        async with tm_session() as session:
            product = await ngsi_ld_mod.run_flow_test(_user=user, session=session)
        raw = dump(product)
        return {
            "startedAt": pick(raw, "started_at", "startedAt"),
            "finishedAt": pick(raw, "finished_at", "finishedAt"),
            "overall": pick(raw, "overall"),
            "steps": pick(raw, "steps", default=[]),
            "entitiesSeeded": pick(raw, "entities_seeded", "entitiesSeeded"),
            "subscriptionsRegistered": pick(
                raw, "subscriptions_registered", "subscriptionsRegistered"
            ),
            **raw,
        }
