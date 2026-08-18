"""Governance proposals and notifications."""

from __future__ import annotations

from typing import Any

from adapter import JsonResult, TmContext

from app.routers import proposals as proposals_mod
from app.schemas.proposals import CreateProposalRequest, DecideProposalRequest
from app.tm.deps import (
    body_dict,
    query_int,
    query_str,
    require_operator,
    require_user,
    tm_session,
)
from app.tm_normalize import dump, pick, to_tm_proposal


class Governance:
    async def list_proposals(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
            product = await proposals_mod.list_proposals_route(
                session=session,
                _user=user,
                status_filter=query_str(ctx, "status"),
                source_type=query_str(ctx, "source_type"),
                pilot_case=query_str(ctx, "pilot_case"),
                limit=query_int(ctx, "limit", 50, ge=1, le=200),
            )
        items = [to_tm_proposal(dump(p)) for p in product.proposals]
        return {"items": items, "total": len(items)}

    async def get_proposal(self, ctx: TmContext, proposal_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
            product = await proposals_mod.get_proposal_route(
                proposal_id=proposal_id,
                session=session,
                _user=user,
            )
        raw = dump(product)
        out = to_tm_proposal(raw)
        comments = []
        for comment in raw.get("comments") or []:
            if not isinstance(comment, dict):
                comment = dump(comment)
            comments.append(
                {
                    "id": pick(comment, "comment_id", "id"),
                    "body": pick(comment, "body"),
                    "createdAt": pick(comment, "created_at", "createdAt"),
                    **comment,
                }
            )
        out["comments"] = comments
        return out

    async def create_proposal(self, ctx: TmContext) -> JsonResult:
        user = require_operator(ctx)
        body = body_dict(ctx)
        request = CreateProposalRequest.model_validate(
            {
                "source_type": body.get("source_type")
                or body.get("sourceType")
                or "inference_alert",
                "source_id": body.get("source_id") or body.get("sourceId") or "manual",
                "pilot_case": body.get("pilot_case") or body.get("pilotCase") or "nestos",
                "title": body.get("title"),
                "summary": body.get("summary") or "",
                "source_payload": body.get("source_payload") or body.get("sourcePayload") or {},
                "transparency": body.get("transparency"),
            }
        )
        async with tm_session() as session:
            product = await proposals_mod.create_proposal_route(
                request=request,
                session=session,
                user=user,
            )
        return JsonResult(to_tm_proposal(dump(product)), status_code=201)

    async def decide(self, ctx: TmContext, proposal_id: str) -> dict[str, Any]:
        user = require_operator(ctx)
        body = body_dict(ctx)
        request = DecideProposalRequest.model_validate(
            {
                "action": body.get("action"),
                "rationale": body.get("rationale") or "",
                "adapted_payload": body.get("adapted_payload") or body.get("adaptedPayload"),
            }
        )
        async with tm_session() as session:
            product = await proposals_mod.decide_proposal_route(
                proposal_id=proposal_id,
                request=request,
                session=session,
                user=user,
            )
        return to_tm_proposal(dump(product))

    async def list_notifications(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
            product = await proposals_mod.list_notifications_route(
                session=session,
                user=user,
                limit=query_int(ctx, "limit", 50, ge=1, le=200),
            )
        raw = dump(product)
        notes = raw.get("notifications") or raw.get("items") or []
        items = []
        for note in notes:
            if not isinstance(note, dict):
                note = dump(note)
            items.append(
                {
                    "id": note.get("notification_id") or note.get("id"),
                    "title": note.get("title") or note.get("body") or "Notification",
                    "read": bool(note.get("read") or note.get("is_read") or note.get("read_at")),
                    "createdAt": note.get("created_at"),
                    "href": None,
                    **note,
                }
            )
        return {"items": items}
