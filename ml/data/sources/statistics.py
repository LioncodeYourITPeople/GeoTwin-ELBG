"""Load Eurostat demographic context features from Garage sidecars."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import pandas as pd

from files.service import garage_is_configured, get_object_stream, list_objects_by_prefix

from ml.data.config import DatasetBuildConfig

logger = logging.getLogger(__name__)


async def _download_json(key: str) -> dict[str, Any]:
    _, chunks = await get_object_stream(key)
    body = b"".join([chunk async for chunk in chunks])
    payload = json.loads(body.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Expected JSON object in {key}")
    return payload


def _flatten_eurostat_sidecar(payload: dict[str, Any]) -> dict[str, Any] | None:
    if payload.get("type") != "demographicContext":
        return None
    pilot_case = payload.get("pilotCase")
    if not pilot_case:
        return None

    row: dict[str, Any] = {"pilot_case": str(pilot_case)}
    values = payload.get("values")
    if isinstance(values, dict):
        for key, value in values.items():
            row[f"eurostat_{key}"] = _to_float(value)
    return row


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


async def _load_eurostat_async(config: DatasetBuildConfig) -> pd.DataFrame:
    if not garage_is_configured():
        return pd.DataFrame()

    objects = await list_objects_by_prefix(
        config.eurostat_sidecar_prefix,
        limit=config.garage_list_limit,
    )
    latest: dict[str, dict[str, Any]] = {}
    for obj in sorted(objects, key=lambda item: item.key):
        if not obj.key.endswith(".json"):
            continue
        try:
            payload = await _download_json(obj.key)
            row = _flatten_eurostat_sidecar(payload)
        except Exception as exc:
            logger.warning("Skipping Eurostat sidecar %s: %s", obj.key, exc)
            continue
        if row is None:
            continue
        pilot = row["pilot_case"]
        if pilot in config.pilot_cases:
            latest[pilot] = row

    if not latest:
        return pd.DataFrame()
    return pd.DataFrame(list(latest.values()))


def load_eurostat_features(config: DatasetBuildConfig) -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []
    try:
        frame = asyncio.run(_load_eurostat_async(config))
        if frame.empty:
            warnings.append("No Eurostat demographic sidecars found")
        return frame, warnings
    except Exception as exc:
        warnings.append(f"Eurostat sidecar load failed: {exc}")
        return pd.DataFrame(), warnings
