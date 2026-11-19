"""Backfill result helpers shared by the HTTP API and Procrastinate worker."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel

from pipelines.backfill.config import BackfillConfig
from pipelines.backfill.orchestrator import BackfillResult


class BackfillSourceSummary(BaseModel):
    slots_attempted: int | None = None
    slots_loaded: int | None = None
    slots_failed: int | None = None
    entities_loaded: int | None = None
    graphs_run: list[str] | None = None
    windows_processed: int | None = None
    items_loaded: int | None = None


class BackfillResponse(BaseModel):
    status: Literal["completed", "completed_with_errors"]
    started_at: datetime
    finished_at: datetime | None
    until: datetime
    end: datetime
    sources: list[str]
    errors: list[str]
    cams: BackfillSourceSummary | None = None
    cams_weather: BackfillSourceSummary | None = None
    static: BackfillSourceSummary | None = None
    sentinel: BackfillSourceSummary | None = None
    dataset_rows: dict[str, int] | None = None


def parse_backfill_datetime(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def backfill_response(config: BackfillConfig, result: BackfillResult) -> BackfillResponse:
    cams_summary = None
    if result.cams is not None:
        cams_summary = BackfillSourceSummary(
            slots_attempted=result.cams.slots_attempted,
            slots_loaded=result.cams.slots_loaded,
            slots_failed=result.cams.slots_failed,
            entities_loaded=result.cams.entities_loaded,
        )
    cams_weather_summary = None
    if result.cams_weather is not None:
        cams_weather_summary = BackfillSourceSummary(
            slots_attempted=result.cams_weather.slots_attempted,
            slots_loaded=result.cams_weather.slots_loaded,
            slots_failed=result.cams_weather.slots_failed,
            entities_loaded=result.cams_weather.entities_loaded,
        )
    static_summary = None
    if result.static is not None:
        static_summary = BackfillSourceSummary(
            graphs_run=list(result.static.graphs_run),
            entities_loaded=result.static.entities_loaded,
        )
    sentinel_summary = None
    if result.sentinel is not None:
        sentinel_summary = BackfillSourceSummary(
            windows_processed=result.sentinel.windows_processed,
            items_loaded=result.sentinel.items_loaded,
        )
    status_value: Literal["completed", "completed_with_errors"] = (
        "completed_with_errors" if result.errors else "completed"
    )
    return BackfillResponse(
        status=status_value,
        started_at=result.started_at,
        finished_at=result.finished_at,
        until=config.until,
        end=config.end,
        sources=list(config.sources),
        errors=list(result.errors),
        cams=cams_summary,
        cams_weather=cams_weather_summary,
        static=static_summary,
        sentinel=sentinel_summary,
        dataset_rows=result.dataset_rows,
    )