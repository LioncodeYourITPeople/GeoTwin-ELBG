from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class Schedulable(Protocol):
    job_id: str
    schedule: str
    description: str


@dataclass(frozen=True, slots=True)
class IngestionJob:
    """Bonobo / twin ingestion graph scheduled by the portable cron kit."""

    job_id: str
    graph: str
    schedule: str
    source: str
    description: str
    runner: str = "pipeline"
    args: tuple[str, ...] = ()
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class GdprJob:
    job_id: str
    schedule: str
    description: str
    aliases: tuple[str, ...] = ()