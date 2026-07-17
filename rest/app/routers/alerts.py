"""Active risk alerts for municipal operators."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from auth.pilot_scope import allowed_pilot_cases
from map.facility_alerts import DEFAULT_ALERT_MAX_AGE_HOURS, fetch_active_alerts
from sharing.access import expanded_pilot_cases

from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireAuthenticated

router = APIRouter(prefix="/alerts", tags=["alerts"])


class ActiveAlertItem(BaseModel):
    pilot_case: str
    origin_pilot: str
    federation_kind: str
    entity_id: str
    pollutant: str
    risk_level: str
    value: float | None = None
    threshold: float | None = None
    source: str
    observed_at: str | None = None


class ActiveAlertListResponse(BaseModel):
    items: list[ActiveAlertItem] = Field(default_factory=list)
    total: int = 0


@router.get("/active", response_model=ActiveAlertListResponse)
async def list_active_alerts(
    user: Annotated[User, Depends(RequireAuthenticated)],
    session: AsyncSession = Depends(get_async_session),
    max_age_hours: int = Query(DEFAULT_ALERT_MAX_AGE_HOURS, ge=1, le=168),
) -> ActiveAlertListResponse:
    base = allowed_pilot_cases(user)
    pilots = await expanded_pilot_cases(session, user, base)
    records = await fetch_active_alerts(
        session,
        max_age_hours=max_age_hours,
        allowed_pilots=pilots if pilots else None,
    )
    items = [ActiveAlertItem.model_validate(item) for item in records]
    return ActiveAlertListResponse(items=items, total=len(items))
