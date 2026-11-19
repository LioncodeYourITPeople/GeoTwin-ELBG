"""CAMS ingestion coverage: expected slots vs historized observations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from pipelines.backfill.slots import align_to_cams_slot, iter_cams_slots


@dataclass(frozen=True, slots=True)
class CoverageGap:
    start: datetime
    end: datetime
    missing_slots: int


def _normalize_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def expected_cams_slots(
    since: datetime,
    until: datetime,
    *,
    step_hours: int = 12,
) -> list[datetime]:
    since_utc = _normalize_utc(since)
    until_utc = _normalize_utc(until)
    return [slot for slot, _date, _time in iter_cams_slots(since_utc, until_utc, step_hours=step_hours)]


def align_observed_slots(
    observed_times: list[datetime],
    *,
    step_hours: int = 12,
) -> set[datetime]:
    return {align_to_cams_slot(ts, step_hours=step_hours) for ts in observed_times}


def merge_missing_slots(
    missing: list[datetime],
    *,
    step_hours: int = 12,
) -> list[CoverageGap]:
    if not missing:
        return []

    step = timedelta(hours=step_hours)
    ordered = sorted(_normalize_utc(ts) for ts in missing)
    gaps: list[CoverageGap] = []
    range_start = ordered[0]
    range_end = ordered[0]
    count = 1

    for slot in ordered[1:]:
        if slot - range_end == step:
            range_end = slot
            count += 1
            continue
        gaps.append(CoverageGap(start=range_start, end=range_end, missing_slots=count))
        range_start = slot
        range_end = slot
        count = 1

    gaps.append(CoverageGap(start=range_start, end=range_end, missing_slots=count))
    return gaps


def build_slot_coverage(
    *,
    since: datetime,
    until: datetime,
    covered_slots: set[datetime],
    step_hours: int = 12,
    include_timeline: bool = True,
    max_timeline_points: int = 600,
) -> dict[str, object]:
    expected = expected_cams_slots(since, until, step_hours=step_hours)
    expected_set = set(expected)
    covered = expected_set & covered_slots
    missing = sorted(expected_set - covered)
    gaps = merge_missing_slots(missing, step_hours=step_hours)

    expected_count = len(expected)
    covered_count = len(covered)
    coverage_pct = round((covered_count / expected_count) * 100, 2) if expected_count else 100.0

    payload: dict[str, object] = {
        "since": _normalize_utc(since).isoformat(),
        "until": _normalize_utc(until).isoformat(),
        "step_hours": step_hours,
        "expected_slots": expected_count,
        "covered_slots": covered_count,
        "missing_slots": len(missing),
        "coverage_pct": coverage_pct,
        "gaps": [
            {
                "start": gap.start.isoformat(),
                "end": gap.end.isoformat(),
                "missing_slots": gap.missing_slots,
            }
            for gap in gaps
        ],
    }

    if include_timeline and expected_count <= max_timeline_points:
        payload["timeline"] = [
            {
                "at": slot.isoformat(),
                "status": "covered" if slot in covered else "missing",
            }
            for slot in expected
        ]
    else:
        payload["timeline"] = []

    return payload