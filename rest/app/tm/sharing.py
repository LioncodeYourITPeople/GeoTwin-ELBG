"""Cross-border data sharing requests and grants."""

from __future__ import annotations

from typing import Any

from adapter import JsonResult, TmContext

from app.routers import sharing as sharing_mod
from app.schemas.sharing import (
    CreateShareRequestBody,
    DecideShareRequestBody,
    RevokeGrantBody,
)
from app.tm.deps import (
    body_dict,
    query_int,
    query_str,
    require_user,
    tm_session,
)
from app.tm_normalize import dump, to_tm_share_grant, to_tm_share_request


class Sharing:
    async def list_requests(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
            product = await sharing_mod.get_share_requests(
                user=user,
                session=session,
                status_filter=query_str(ctx, "status"),
                limit=query_int(ctx, "limit", 50, ge=1, le=200),
            )
        raw = dump(product)
        requests = raw.get("requests") or []
        items = [
            to_tm_share_request(dump(r) if not isinstance(r, dict) else r) for r in requests
        ]
        return {"items": items, "total": raw.get("total", len(items))}

    async def create_request(self, ctx: TmContext) -> JsonResult:
        user = require_user(ctx)
        body = body_dict(ctx)
        product_body = CreateShareRequestBody(
            dataset_id=body.get("datasetId") or body.get("dataset_id"),
            consumer_pilot=body.get("consumerPilot") or body.get("consumer_pilot"),
            purpose=body.get("purpose") or "cross-border-research",
        )
        async with tm_session() as session:
            product = await sharing_mod.post_share_request(
                body=product_body,
                user=user,
                session=session,
            )
        return JsonResult(to_tm_share_request(dump(product)), status_code=201)

    async def decide_request(self, ctx: TmContext, request_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        body = body_dict(ctx)
        product_body = DecideShareRequestBody(
            action=body.get("action", "approve"),
            rationale=body.get("rationale"),
        )
        async with tm_session() as session:
            product = await sharing_mod.post_decide_share_request(
                request_id=request_id,
                body=product_body,
                user=user,
                session=session,
            )
        return to_tm_share_request(dump(product))

    async def list_grants(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
            product = await sharing_mod.get_share_grants(
                user=user,
                session=session,
                dataset_id=query_str(ctx, "dataset_id"),
            )
        raw = dump(product)
        grants = raw.get("grants") or []
        items = [to_tm_share_grant(dump(g) if not isinstance(g, dict) else g) for g in grants]
        return {"items": items, "total": raw.get("total", len(items))}

    async def revoke_grant(self, ctx: TmContext, grant_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        product_body = RevokeGrantBody(rationale=body_dict(ctx).get("rationale"))
        async with tm_session() as session:
            product = await sharing_mod.post_revoke_grant(
                grant_id=grant_id,
                body=product_body,
                user=user,
                session=session,
            )
        return to_tm_share_grant(dump(product))

    async def audit(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
            product = await sharing_mod.get_share_audit(
                user=user,
                session=session,
                request_id=query_str(ctx, "request_id"),
                limit=query_int(ctx, "limit", 100, ge=1, le=500),
            )
        raw = dump(product)
        events = raw.get("events") or raw.get("items") or []
        items = []
        for evt in events:
            if not isinstance(evt, dict):
                evt = dump(evt)
            items.append(
                {
                    "id": evt.get("event_id") or evt.get("id"),
                    "eventType": evt.get("event_type") or evt.get("eventType"),
                    "requestId": evt.get("request_id"),
                    "grantId": evt.get("grant_id"),
                    "actorName": evt.get("actor_name") or evt.get("actor"),
                    "createdAt": evt.get("created_at"),
                    "payload": evt.get("payload") or {},
                    **evt,
                }
            )
        return {"items": items}
