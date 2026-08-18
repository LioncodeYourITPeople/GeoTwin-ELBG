"""Active alerts and ack/dismiss/proposal actions."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from adapter import JsonResult, TmContext, TwinError
from auth.models import User
from map.facility_alerts import DEFAULT_ALERT_MAX_AGE_HOURS

from app.routers import alerts as alerts_mod
from app.routers import proposals as proposals_mod
from app.schemas.proposals import CreateProposalRequest
from app.tm.deps import body_dict, query_int, require_operator, require_user, tm_session
from app.tm_normalize import alert_id_from_raw, dump, iso_now, to_tm_alert, to_tm_proposal

_ALERT_STATE: dict[str, dict[str, Any]] = {}


async def _collect_tm_alerts(
    user: User,
    session: AsyncSession,
    *,
    max_age_hours: int,
    include_dismissed: bool = False,
) -> list[dict[str, Any]]:
    product = await alerts_mod.list_active_alerts(
        user=user,
        session=session,
        max_age_hours=max_age_hours,
    )
    items: list[dict[str, Any]] = []
    for alert in product.items:
        raw = dump(alert)
        alert_id = alert_id_from_raw(raw)
        state = _ALERT_STATE.get(alert_id) or {}
        if state.get("dismissedAt") and not include_dismissed:
            continue
        items.append(to_tm_alert(raw, overrides=state))
    return items


class Alerts:
    async def active(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        max_age_hours = query_int(
            ctx, "max_age_hours", DEFAULT_ALERT_MAX_AGE_HOURS, ge=1, le=168
        )
        async with tm_session() as session:
            items = await _collect_tm_alerts(user, session, max_age_hours=max_age_hours)
        return {"items": items, "total": len(items)}

    async def get(self, ctx: TmContext, alert_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        max_age_hours = query_int(
            ctx, "max_age_hours", DEFAULT_ALERT_MAX_AGE_HOURS, ge=1, le=168
        )
        async with tm_session() as session:
            items = await _collect_tm_alerts(
                user,
                session,
                max_age_hours=max_age_hours,
                include_dismissed=True,
            )
        for item in items:
            if item.get("id") == alert_id:
                return item
        if alert_id in _ALERT_STATE:
            return {"id": alert_id, **_ALERT_STATE[alert_id]}
        raise TwinError(404, "not_found", "Alert not found")

    async def acknowledge(self, ctx: TmContext, alert_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        body = body_dict(ctx)
        async with tm_session() as session:
            items = await _collect_tm_alerts(
                user,
                session,
                max_age_hours=DEFAULT_ALERT_MAX_AGE_HOURS,
                include_dismissed=True,
            )
        found = next((item for item in items if item.get("id") == alert_id), None)
        if found is None:
            raise TwinError(404, "not_found", "Alert not found")
        state = {
            **(_ALERT_STATE.get(alert_id) or {}),
            "acknowledgedAt": iso_now(),
            "detail": body.get("note"),
        }
        _ALERT_STATE[alert_id] = state
        return to_tm_alert(found, overrides=state)

    async def dismiss(self, ctx: TmContext, alert_id: str) -> dict[str, Any]:
        user = require_user(ctx)
        body = body_dict(ctx)
        async with tm_session() as session:
            items = await _collect_tm_alerts(
                user,
                session,
                max_age_hours=DEFAULT_ALERT_MAX_AGE_HOURS,
                include_dismissed=True,
            )
        found = next((item for item in items if item.get("id") == alert_id), None)
        if found is None:
            raise TwinError(404, "not_found", "Alert not found")
        state = {
            **(_ALERT_STATE.get(alert_id) or {}),
            "dismissedAt": iso_now(),
            "detail": body.get("note"),
        }
        _ALERT_STATE[alert_id] = state
        return to_tm_alert(found, overrides=state)

    async def create_proposal(self, ctx: TmContext, alert_id: str) -> JsonResult:
        user = require_operator(ctx)
        body = body_dict(ctx)
        async with tm_session() as session:
            items = await _collect_tm_alerts(
                user,
                session,
                max_age_hours=DEFAULT_ALERT_MAX_AGE_HOURS,
                include_dismissed=True,
            )
            found = next((item for item in items if item.get("id") == alert_id), None)
            if found is None:
                raise TwinError(404, "not_found", "Alert not found")
            request = CreateProposalRequest(
                source_type="inference_alert",
                source_id=alert_id,
                pilot_case=str(found.get("pilotCase") or found.get("pilot_case") or "nestos"),
                title=str(body.get("title") or found.get("title") or f"Alert {alert_id}"),
                summary=str(body.get("summary") or found.get("detail") or ""),
                source_payload=found,
            )
            product = await proposals_mod.create_proposal_route(
                request=request,
                session=session,
                user=user,
            )
        return JsonResult(to_tm_proposal(dump(product)), status_code=201)
