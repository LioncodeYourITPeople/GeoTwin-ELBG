"""Load air-quality observations from TimescaleDB with Garage fallback."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.ngsi_history import NgsiObservationHistory
from files.service import garage_is_configured, get_object_stream, list_objects_by_prefix

from ml.data.async_bridge import run_async, run_with_session
from ml.data.config import DatasetBuildConfig
from ml.data.garage import list_all_objects_by_prefix
from ml.data.sources.base import flatten_air_quality_entity, rows_to_dataframe

logger = logging.getLogger(__name__)

ENTITY_TYPE = "AirQualityObserved"


async def _load_from_timescale(
    session: AsyncSession,
    *,
    start: datetime,
    end: datetime,
    pilot_cases: tuple[str, ...],
) -> pd.DataFrame:
    query = (
        select(NgsiObservationHistory)
        .where(NgsiObservationHistory.entity_type == ENTITY_TYPE)
        .where(NgsiObservationHistory.observed_at >= start)
        .where(NgsiObservationHistory.observed_at <= end)
        .order_by(NgsiObservationHistory.observed_at)
    )
    result = await session.execute(query)
    rows: list[dict[str, Any]] = []
    for record in result.scalars():
        row = flatten_air_quality_entity(record.payload)
        if row is None:
            continue
        if row["pilot_case"] not in pilot_cases:
            continue
        rows.append(row)
    return rows_to_dataframe(rows)


async def _download_json(key: str) -> dict[str, Any]:
    _, chunks = await get_object_stream(key)
    body = b"".join([chunk async for chunk in chunks])
    payload = json.loads(body.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Expected JSON object in {key}")
    return payload


async def _list_garage_objects(prefix: str, limit: int | None) -> list[Any]:
    if limit is None:
        return await list_all_objects_by_prefix(prefix)
    return await list_objects_by_prefix(prefix, limit=limit)


async def _load_from_garage(
    *,
    prefix: str,
    start: datetime,
    end: datetime,
    pilot_cases: tuple[str, ...],
    limit: int | None,
) -> pd.DataFrame:
    if not garage_is_configured():
        return pd.DataFrame()

    objects = await _list_garage_objects(prefix, limit)
    rows: list[dict[str, Any]] = []
    for obj in objects:
        if not obj.key.endswith(".json"):
            continue
        try:
            payload = await _download_json(obj.key)
        except Exception as exc:
            logger.warning("Skipping Garage object %s: %s", obj.key, exc)
            continue

        row = flatten_air_quality_entity(payload)
        if row is None:
            continue
        if row["pilot_case"] not in pilot_cases:
            continue
        if row["observed_at"] < start or row["observed_at"] > end:
            continue
        rows.append(row)

    return rows_to_dataframe(rows)


async def load_air_quality_async(
    config: DatasetBuildConfig,
) -> tuple[pd.DataFrame, list[str]]:
    """Load pollution observations; TimescaleDB first, Garage sidecars as fallback."""
    warnings: list[str] = []
    frame = pd.DataFrame()

    try:
        frame = await run_with_session(
            lambda session: _load_from_timescale(
                session,
                start=config.start,
                end=config.end,
                pilot_cases=config.pilot_cases,
            ),
        )
        if not frame.empty:
            logger.info("Loaded %d air-quality rows from TimescaleDB", len(frame))
            return frame, warnings
        warnings.append("TimescaleDB returned no AirQualityObserved rows for the date range")
    except Exception as exc:
        warnings.append(f"TimescaleDB air-quality read failed: {exc}")
        logger.warning("TimescaleDB read failed, falling back to Garage: %s", exc)

    try:
        frame = await _load_from_garage(
            prefix=config.cams_sidecar_prefix,
            start=config.start,
            end=config.end,
            pilot_cases=config.pilot_cases,
            limit=config.garage_list_limit,
        )
        if frame.empty:
            warnings.append("Garage CAMS sidecars returned no rows for the date range")
        else:
            logger.info("Loaded %d air-quality rows from Garage sidecars", len(frame))
    except Exception as exc:
        warnings.append(f"Garage air-quality read failed: {exc}")

    return frame, warnings


def load_air_quality(config: DatasetBuildConfig) -> tuple[pd.DataFrame, list[str]]:
    return run_async(load_air_quality_async(config))
