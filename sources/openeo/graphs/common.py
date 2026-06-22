"""Shared openEO process graph building blocks."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sources.models import GeoBBox, TimeRange
from sources.openeo.models import OpenEoProcessGraph


def default_time_range(*, composite_days: int) -> TimeRange:
    end = datetime.now(UTC)
    start = end - timedelta(days=composite_days)
    return TimeRange(start=start, end=end)


def spatial_extent(bbox: GeoBBox) -> dict[str, float]:
    return {
        "west": bbox.west,
        "south": bbox.south,
        "east": bbox.east,
        "north": bbox.north,
    }


def temporal_extent(time_range: TimeRange) -> list[str]:
    start = time_range.start.date().isoformat()
    end = time_range.end.date().isoformat()
    return [start, end]


def load_collection_node(
    node_id: str,
    *,
    collection_id: str,
    bbox: GeoBBox,
    time_range: TimeRange,
    bands: list[str],
    max_cloud_cover: float | None = None,
) -> dict[str, Any]:
    arguments: dict[str, Any] = {
        "id": collection_id,
        "spatial_extent": spatial_extent(bbox),
        "temporal_extent": temporal_extent(time_range),
        "bands": bands,
    }
    if max_cloud_cover is not None:
        arguments["max_cloud_cover"] = max_cloud_cover
    return {
        node_id: {
            "process_id": "load_collection",
            "arguments": arguments,
        },
    }


def mask_scl_node(
    node_id: str,
    *,
    data_node: str,
    scl_node: str,
    clear_values: list[int],
) -> dict[str, Any]:
    """Mask datacube using Sentinel-2 SCL clear-sky class values."""
    mask_logic: dict[str, Any] = {
        "process_id": "eq",
        "arguments": {
            "x": {"from_node": scl_node},
            "y": clear_values[0],
            "case": "ignore",
        },
    }
    for value in clear_values[1:]:
        mask_logic = {
            "process_id": "or",
            "arguments": {
                "x": mask_logic,
                "y": {
                    "process_id": "eq",
                    "arguments": {
                        "x": {"from_node": scl_node},
                        "y": value,
                        "case": "ignore",
                    },
                },
            },
        }
    return {
        node_id: {
            "process_id": "mask",
            "arguments": {
                "data": {"from_node": data_node},
                "mask": mask_logic,
            },
        },
    }


def aggregate_temporal_node(
    node_id: str,
    *,
    data_node: str,
    reducer: str,
) -> dict[str, Any]:
    return {
        node_id: {
            "process_id": "aggregate_temporal",
            "arguments": {
                "data": {"from_node": data_node},
                "reducer": {
                    "process_id": reducer,
                    "arguments": {},
                },
            },
        },
    }


def apply_formula_node(
    node_id: str,
    *,
    data_node: str,
    formula: str,
) -> dict[str, Any]:
    return {
        node_id: {
            "process_id": "apply",
            "arguments": {
                "data": {"from_node": data_node},
                "process": "formula",
                "formula": formula,
            },
        },
    }


def save_result_node(
    node_id: str,
    *,
    data_node: str,
    format: str = "GTiff",
) -> dict[str, Any]:
    return {
        node_id: {
            "process_id": "save_result",
            "arguments": {
                "data": {"from_node": data_node},
                "format": format,
                "options": {
                    "tiled": True,
                    "compress": "deflate",
                },
            },
        },
    }


def merge_graph(*parts: dict[str, Any]) -> dict[str, Any]:
    graph: dict[str, Any] = {}
    for part in parts:
        graph.update(part)
    return graph


def build_graph(nodes: dict[str, Any]) -> OpenEoProcessGraph:
    return OpenEoProcessGraph(graph=nodes)
