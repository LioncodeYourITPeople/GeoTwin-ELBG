"""Unit tests for CAMS slot coverage helpers."""

from datetime import UTC, datetime

from pipelines.backfill.coverage import (
    align_observed_slots,
    build_slot_coverage,
    merge_missing_slots,
)
from pipelines.backfill.slots import align_to_cams_slot


def test_align_to_cams_slot_snaps_to_cycle():
    ts = datetime(2024, 6, 1, 14, 30, tzinfo=UTC)
    assert align_to_cams_slot(ts) == datetime(2024, 6, 1, 12, 0, tzinfo=UTC)


def test_merge_missing_slots_groups_contiguous_gaps():
    slots = [
        datetime(2024, 1, 1, 0, tzinfo=UTC),
        datetime(2024, 1, 1, 12, tzinfo=UTC),
        datetime(2024, 1, 2, 12, tzinfo=UTC),
    ]
    gaps = merge_missing_slots(slots, step_hours=12)
    assert len(gaps) == 2
    assert gaps[0].missing_slots == 2
    assert gaps[1].missing_slots == 1


def test_build_slot_coverage_counts_and_timeline():
    since = datetime(2024, 1, 1, 0, tzinfo=UTC)
    until = datetime(2024, 1, 1, 12, tzinfo=UTC)
    covered = align_observed_slots([datetime(2024, 1, 1, 0, 30, tzinfo=UTC)])
    report = build_slot_coverage(
        since=since,
        until=until,
        covered_slots=covered,
        step_hours=12,
    )
    assert report["expected_slots"] == 2
    assert report["covered_slots"] == 1
    assert report["missing_slots"] == 1
    assert len(report["timeline"]) == 2