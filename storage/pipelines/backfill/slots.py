"""Time slot iterators for historical ingestion."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

from sources.cams.models import CAMS_FORECAST_CYCLES


def _normalize_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _cycle_hours(step_hours: int) -> tuple[int, ...]:
    if step_hours == 12:
        return CAMS_FORECAST_CYCLES
    return tuple(range(0, 24, step_hours))


def align_to_cams_slot(
    value: datetime,
    *,
    step_hours: int = 12,
) -> datetime:
    """Snap a timestamp to the CAMS forecast cycle boundary it belongs to."""
    if step_hours <= 0:
        raise ValueError("step_hours must be positive")

    current = _normalize_utc(value)
    cycle_hours = _cycle_hours(step_hours)
    slot = current.replace(minute=0, second=0, microsecond=0)
    hour = slot.hour
    aligned_hour = cycle_hours[0]
    for candidate in cycle_hours:
        if hour >= candidate:
            aligned_hour = candidate
    slot = slot.replace(hour=aligned_hour)
    if slot > current:
        previous_index = cycle_hours.index(aligned_hour) - 1
        if previous_index >= 0:
            slot = slot.replace(hour=cycle_hours[previous_index])
        else:
            slot = (slot - timedelta(days=1)).replace(hour=cycle_hours[-1])
    return slot


def iter_cams_slots(
    start: datetime,
    end: datetime,
    *,
    step_hours: int = 12,
) -> Iterator[tuple[datetime, str, str]]:
    """Yield UTC timestamps and CAMS retrieve (date, time) pairs from start to end.

    When ``step_hours`` is 12, slots align with CAMS forecast cycles (00:00 and 12:00).
    """
    if step_hours <= 0:
        raise ValueError("step_hours must be positive")

    current = _normalize_utc(start)
    end_utc = _normalize_utc(end)
    if current > end_utc:
        return

    cycle_hours = _cycle_hours(step_hours)

    slot = align_to_cams_slot(current, step_hours=step_hours)
    if slot < current:
        next_index = cycle_hours.index(slot.hour) + 1
        if next_index < len(cycle_hours):
            slot = slot.replace(hour=cycle_hours[next_index])
        else:
            slot = (slot + timedelta(days=1)).replace(hour=cycle_hours[0])

    while slot <= end_utc:
        yield slot, slot.date().isoformat(), f"{slot.hour:02d}:00"
        next_index = cycle_hours.index(slot.hour) + 1
        if next_index < len(cycle_hours):
            slot = slot.replace(hour=cycle_hours[next_index])
        else:
            slot = (slot + timedelta(days=1)).replace(hour=cycle_hours[0])
