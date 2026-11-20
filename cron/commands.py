"""GeoTwin command builders for ``vendor.cron`` (ingestion, GDPR, etc.)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from cron.types import GdprJob, IngestionJob
from geotwin_paths import repo_root
from vendor.cron.commands import command_for

GDPR_RETENTION_SCRIPT = "cron/gdpr_retention.py"


def ingestion_command(python: Path, job: IngestionJob) -> list[str]:
    if job.runner == "ml":
        return [str(python), "-m", "ml", job.graph, *job.args]
    if job.runner == "report":
        return [str(python), "-m", "reports", job.graph, *job.args]
    return [str(python), "-m", "pipelines.run", job.graph]


def gdpr_command(python: Path, job: GdprJob, *, script: Path) -> list[str]:
    del job
    return [str(python), str(script)]


def build_command(job: Any, python: Path) -> list[str]:
    if isinstance(job, IngestionJob):
        return ingestion_command(python, job)
    if isinstance(job, GdprJob):
        script = repo_root() / GDPR_RETENTION_SCRIPT
        return gdpr_command(python, job, script=script)
    return command_for(job, python=python)