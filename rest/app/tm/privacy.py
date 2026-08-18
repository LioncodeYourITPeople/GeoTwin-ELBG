"""Current user, privacy, compliance notice, and access audit."""

from __future__ import annotations

from typing import Any

from adapter import JsonResult, TmContext
from auth.pilot_scope import allowed_pilot_cases

from app.tm.deps import body_dict, query_int, require_admin, require_user, tm_session
from app.tm_normalize import dump, iso_now, pick


class Privacy:
    async def me(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        return {
            "username": user.username or user.sub,
            "roles": sorted(user.roles),
            "pilotCases": list(allowed_pilot_cases(user)),
            "sub": user.sub,
            "email": user.email,
            "name": user.name,
        }

    async def export(self, ctx: TmContext) -> dict[str, Any]:
        from db.gdpr import export_user_data

        user = require_user(ctx)
        async with tm_session() as session:
            data = await export_user_data(session, user.sub)
        return {
            "exportedAt": data.get("exported_at") or iso_now(),
            "subject": user.username or user.sub,
            "data": data,
        }

    async def erasure_request(self, ctx: TmContext) -> JsonResult:
        from app.routers.privacy import request_erasure
        from app.schemas.privacy import ErasureRequestBody

        user = require_user(ctx)
        body = body_dict(ctx)
        rationale = body.get("rationale") or body.get("reason")
        async with tm_session() as session:
            product = await request_erasure(
                body=ErasureRequestBody(reason=rationale),
                user=user,
                session=session,
            )
        raw = dump(product)
        return JsonResult(
            {
                "accepted": True,
                "requestId": pick(raw, "request_id", "requestId"),
                "status": pick(raw, "status", default="queued"),
                **raw,
            },
            status_code=202,
        )

    async def ai_notice(self, ctx: TmContext) -> dict[str, Any]:
        from app.routers.compliance import get_ai_notice

        require_user(ctx)
        product = await get_ai_notice()
        raw = dump(product)
        return {
            "title": "AI system notice",
            "body": pick(raw, "disclaimer_en", "disclaimer", "body")
            or "Advisory outputs only; human review required.",
            "regulationRefs": pick(
                raw, "regulation_refs", "regulationRefs", default=["EU AI Act — limited risk"]
            ),
            "updatedAt": "2026-01-01T00:00:00Z",
            **raw,
        }

    async def audit_access(self, ctx: TmContext) -> dict[str, Any]:
        from app.routers.admin_audit import list_access_audit

        user = require_admin(ctx)
        async with tm_session() as session:
            product = await list_access_audit(
                _admin=user,
                session=session,
                limit=query_int(ctx, "limit", 100, ge=1, le=500),
                offset=query_int(ctx, "offset", 0, ge=0),
            )
        raw = dump(product)
        items = []
        for evt in raw.get("items") or []:
            if not isinstance(evt, dict):
                evt = dump(evt)
            items.append(
                {
                    "id": pick(evt, "event_id", "id"),
                    "actor": pick(evt, "actor_sub_hash", "actor"),
                    "action": pick(evt, "method", "action"),
                    "resource": pick(evt, "path", "resource", "resource_id"),
                    "createdAt": pick(evt, "created_at", "createdAt"),
                    **evt,
                }
            )
        return {"items": items, "total": raw.get("total", len(items))}
