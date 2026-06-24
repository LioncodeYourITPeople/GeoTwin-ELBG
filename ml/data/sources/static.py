"""Load static OSM road-network covariates from Garage sidecars."""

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


async def _download_json(key: str) -> dict[str, Any]:
    _, chunks = await get_object_stream(key)
    body = b"".join([chunk async for chunk in chunks])
    payload = json.loads(body.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Expected JSON object in {key}")
    return payload


def _flatten_osm_sidecar(payload: dict[str, Any]) -> dict[str, Any] | None:
    if payload.get("type") != "roadNetworkSummary":
        return None
    pilot_case = payload.get("pilotCase")
    if not pilot_case:
        return None

    row: dict[str, Any] = {
        "pilot_case": str(pilot_case),
        "osm_road_count": _to_float(payload.get("roadCount")),
    }
    highway_types = payload.get("highwayTypes")
    if isinstance(highway_types, dict):
        for highway, count in highway_types.items():
            safe_name = str(highway).replace(" ", "_").lower()
            row[f"osm_hwy_{safe_name}"] = _to_float(count)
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


async def load_osm_features_async(
    config: DatasetBuildConfig,
) -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []
    if not garage_is_configured():
        warnings.append("Garage is not configured; OSM sidecars unavailable")
        return pd.DataFrame(), warnings

    try:
        objects = await _list_garage_objects(
            config.osm_sidecar_prefix,
            config.garage_list_limit,
        )
        latest: dict[str, dict[str, Any]] = {}
        for obj in sorted(objects, key=lambda item: item.key):
            if not obj.key.endswith(".json"):
                continue
            try:
                payload = await _download_json(obj.key)
                row = _flatten_osm_sidecar(payload)
            except Exception as exc:
                logger.warning("Skipping OSM sidecar %s: %s", obj.key, exc)
                continue
            if row is None:
                continue
            pilot = row["pilot_case"]
            if pilot in config.pilot_cases:
                latest[pilot] = row

        if not latest:
            warnings.append("No OSM road-network sidecars found")
            return pd.DataFrame(), warnings
        return pd.DataFrame(list(latest.values())), warnings
    except Exception as exc:
        warnings.append(f"OSM sidecar load failed: {exc}")
        return pd.DataFrame(), warnings


def load_osm_features(config: DatasetBuildConfig) -> tuple[pd.DataFrame, list[str]]:
    return run_async(load_osm_features_async(config))
