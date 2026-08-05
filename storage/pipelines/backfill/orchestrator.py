"""Orchestrate historical backfill across ingestion sources."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from geotwin_paths import training_dataset_dir
from ml.data.builder import build_training_dataset
from ml.data.config import DatasetBuildConfig

from pipelines.backfill.cams import CamsBackfillResult, backfill_cams, backfill_cams_weather
from pipelines.backfill.config import BackfillConfig
from pipelines.backfill.sentinel import SentinelBackfillResult, backfill_sentinel_catalog
from pipelines.backfill.static import StaticBackfillResult, backfill_static_sources

logger = logging.getLogger(__name__)


@dataclass
class BackfillResult:
    started_at: datetime
    finished_at: datetime | None = None
    cams: CamsBackfillResult | None = None
    cams_weather: CamsBackfillResult | None = None
    static: StaticBackfillResult | None = None
    sentinel: SentinelBackfillResult | None = None
    dataset_rows: dict[str, int] | None = None
    errors: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        if self.errors:
            return "completed_with_errors"
        return "completed"


def _build_training_data(config: BackfillConfig) -> dict[str, int]:
    output = Path(config.dataset_output) if config.dataset_output else training_dataset_dir()
    build_config = DatasetBuildConfig(
        start=config.until,
        end=config.end,
        output_dir=output,
        garage_list_limit=None,
    )
    result = build_training_dataset(build_config)
    return {
        "train": result.train_rows,
        "val": result.val_rows,
        "test": result.test_rows,
    }


def run_backfill(config: BackfillConfig) -> BackfillResult:
    started_at = datetime.now(UTC)
    result = BackfillResult(started_at=started_at)
    sources = config.normalized_sources()

    logger.info(
        "Starting backfill from %s to %s (sources=%s)",
        config.until.isoformat(),
        config.end.isoformat(),
        ", ".join(sources),
    )

    if "cams" in sources:
        try:
            result.cams = backfill_cams(config)
        except Exception as exc:
            logger.exception("CAMS air-quality backfill failed")
            result.errors.append(f"cams: {exc}")

    if "cams-weather" in sources:
        try:
            result.cams_weather = backfill_cams_weather(config)
        except Exception as exc:
            logger.exception("CAMS weather backfill failed")
            result.errors.append(f"cams-weather: {exc}")

    if "static" in sources:
        try:
            result.static = backfill_static_sources(config)
        except Exception as exc:
            logger.exception("Static source backfill failed")
            result.errors.append(f"static: {exc}")

    if "sentinel" in sources:
        try:
            result.sentinel = backfill_sentinel_catalog(config)
        except Exception as exc:
            logger.exception("Sentinel backfill failed")
            result.errors.append(f"sentinel: {exc}")

    if config.build_dataset:
        try:
            result.dataset_rows = _build_training_data(config)
        except Exception as exc:
            logger.exception("Dataset build after backfill failed")
            result.errors.append(f"dataset: {exc}")

    result.finished_at = datetime.now(UTC)
    return result
