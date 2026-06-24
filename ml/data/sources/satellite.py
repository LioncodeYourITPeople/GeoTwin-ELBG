"""Load Sentinel environmental indicator layers from PostGIS catalog."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.raster_layers import EnvironmentalRasterLayer
from ml.data.async_bridge import run_async, run_with_session
from ml.data.config import DatasetBuildConfig
from ml.data.schema import SATELLITE_INDICATORS

logger = logging.getLogger(__name__)


async def _load_layers(
    session: AsyncSession,
    *,
    start: datetime,
    end: datetime,
    pilot_cases: tuple[str, ...],
) -> pd.DataFrame:
    query = (
        select(EnvironmentalRasterLayer)
        .where(EnvironmentalRasterLayer.observed_at >= start)
        .where(EnvironmentalRasterLayer.observed_at <= end)
        .where(EnvironmentalRasterLayer.pilot_region.in_(pilot_cases))
        .where(EnvironmentalRasterLayer.indicator.in_(SATELLITE_INDICATORS))
        .order_by(EnvironmentalRasterLayer.observed_at)
    )
    result = await session.execute(query)
    rows: list[dict[str, Any]] = []
    for layer in result.scalars():
        stats = layer.stats if isinstance(layer.stats, dict) else {}
        rows.append(
            {
                "observed_at": layer.observed_at,
                "pilot_case": layer.pilot_region,
                "indicator": layer.indicator,
                "sat_mean": _to_float(stats.get("mean")),
                "sat_std": _to_float(stats.get("std")),
            },
        )

    if not rows:
        return pd.DataFrame()

    long_frame = pd.DataFrame(rows)
    long_frame["observed_at"] = pd.to_datetime(long_frame["observed_at"], utc=True)

    wide = long_frame.pivot_table(
        index=["observed_at", "pilot_case"],
        columns="indicator",
        values=["sat_mean", "sat_std"],
        aggfunc="last",
    )
    wide.columns = [
        f"sat_{indicator}_{stat.removeprefix('sat_')}"
        for stat, indicator in wide.columns
    ]
    return wide.reset_index()


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


async def load_satellite_layers_async(
    config: DatasetBuildConfig,
) -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []
    try:
        frame = await run_with_session(
            lambda session: _load_layers(
                session,
                start=config.start,
                end=config.end,
                pilot_cases=config.pilot_cases,
            ),
        )
        if frame.empty:
            warnings.append("No Sentinel raster layers found in PostGIS for the date range")
        return frame, warnings
    except Exception as exc:
        warnings.append(f"Satellite layer load failed: {exc}")
        return pd.DataFrame(), warnings


def load_satellite_layers(config: DatasetBuildConfig) -> tuple[pd.DataFrame, list[str]]:
    return run_async(load_satellite_layers_async(config))
