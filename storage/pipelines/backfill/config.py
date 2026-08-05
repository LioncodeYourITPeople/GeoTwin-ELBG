"""Configuration for historical source backfill."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal

BackfillSource = Literal["cams", "cams-weather", "static", "sentinel", "all"]

DEFAULT_BACKFILL_SOURCES: tuple[BackfillSource, ...] = (
    "cams",
    "cams-weather",
    "static",
    "sentinel",
)


def default_until() -> datetime:
    return datetime.now(UTC) - timedelta(days=365)


def default_end() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class BackfillConfig:
    """Fetch ingested history from ``until`` through ``end`` (inclusive start)."""

    until: datetime
    end: datetime = field(default_factory=default_end)
    sources: tuple[BackfillSource, ...] = DEFAULT_BACKFILL_SOURCES
    resume: bool = True
    build_dataset: bool = False
    dataset_output: str | None = None
    cams_slot_hours: int = 12
    cams_request_delay_seconds: float = 2.0
    cams_poll_interval: float = 15.0
    cams_poll_timeout: float = 3600.0
    cams_slot_retries: int = 3
    sentinel_chunk_days: int = 14

    def normalized_sources(self) -> tuple[str, ...]:
        if "all" in self.sources:
            return ("cams", "cams-weather", "static", "sentinel")
        return tuple(dict.fromkeys(self.sources))

    @classmethod
    def from_cli(
        cls,
        *,
        until: datetime | None = None,
        end: datetime | None = None,
        sources: tuple[BackfillSource, ...] | None = None,
        resume: bool = True,
        build_dataset: bool = False,
        dataset_output: str | None = None,
        cams_request_delay_seconds: float = 2.0,
        cams_poll_interval: float = 15.0,
        cams_poll_timeout: float = 3600.0,
        cams_slot_retries: int = 3,
    ) -> BackfillConfig:
        resolved_until = until or default_until()
        resolved_end = end or default_end()
        if resolved_until.tzinfo is None:
            resolved_until = resolved_until.replace(tzinfo=UTC)
        else:
            resolved_until = resolved_until.astimezone(UTC)
        if resolved_end.tzinfo is None:
            resolved_end = resolved_end.replace(tzinfo=UTC)
        else:
            resolved_end = resolved_end.astimezone(UTC)
        if resolved_until >= resolved_end:
            raise ValueError("`until` must be earlier than `end`")

        return cls(
            until=resolved_until,
            end=resolved_end,
            sources=sources or DEFAULT_BACKFILL_SOURCES,
            resume=resume,
            build_dataset=build_dataset,
            dataset_output=dataset_output,
            cams_request_delay_seconds=cams_request_delay_seconds,
            cams_poll_interval=cams_poll_interval,
            cams_poll_timeout=cams_poll_timeout,
            cams_slot_retries=cams_slot_retries,
        )
