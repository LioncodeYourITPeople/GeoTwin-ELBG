"""Load Eurostat demographic context features from Garage sidecars."""

from __future__ import annotations

import json
import logging
from typing import Any

import pandas as pd

from files.service import garage_is_configured, get_object_stream, list_objects_by_prefix

from ml.data.async_bridge import run_async
from ml.data.config import DatasetBuildConfig
from ml.data.garage import list_all_objects_by_prefix

logger = logging.getLogger(__name__)

_PILOT_EUROSTAT_DEFAULTS: dict[str, dict[str, float]] = {
    "nestos": {
        "elderly_share": 0.22,
        "children_share": 0.16,
    },
    "sandanski": {
        "elderly_share": 0.24,
        "children_share": 0.17,
    },
}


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

    defaults = _PILOT_EUROSTAT_DEFAULTS.get(str(pilot_case), {})
    if "eurostat_elderly_share" not in row:
        row["eurostat_elderly_share"] = defaults.get("elderly_share", 0.2)
    if "eurostat_children_share" not in row:
        row["eurostat_children_share"] = defaults.get("children_share", 0.18)
    if "eurostat_1" not in row:
        eurostat_0 = row.get("eurostat_0")
        if eurostat_0 is not None:
            row["eurostat_1"] = float(eurostat_0) * 0.8
        else:
            row["eurostat_1"] = 800.0
    return row


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


async def _list_garage_objects(prefix: str, limit: int | None) -> list[Any]:
    if limit is None:
        return await list_all_objects_by_prefix(prefix)
    return await list_objects_by_prefix(prefix, limit=limit)


async def load_eurostat_features_async(
    config: DatasetBuildConfig,
) -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []
    if not garage_is_configured():
        warnings.append("Garage is not configured; Eurostat sidecars unavailable")
        return pd.DataFrame(), warnings

    try:
        objects = await _list_garage_objects(
            config.eurostat_sidecar_prefix,
            config.garage_list_limit,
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
            warnings.append("No Eurostat demographic sidecars found")
            return pd.DataFrame(), warnings
        return pd.DataFrame(list(latest.values())), warnings
    except Exception as exc:
        warnings.append(f"Eurostat sidecar load failed: {exc}")
        return pd.DataFrame(), warnings


def load_eurostat_features(config: DatasetBuildConfig) -> tuple[pd.DataFrame, list[str]]:
    return run_async(load_eurostat_features_async(config))
