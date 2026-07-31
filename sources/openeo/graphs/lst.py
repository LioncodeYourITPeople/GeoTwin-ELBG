"""LST process graph — Sentinel-3 SLSTR (CDSE-compatible)."""

from __future__ import annotations

from sources.models import GeoBBox, TimeRange
from sources.openeo.collections import S3_BAND_LST, SENTINEL3_SLSTR_LST
from sources.openeo.graphs.common import (
    build_graph,
    default_time_range,
    export_ard_node,
    load_collection_node,
    merge_graph,
    reduce_temporal_node,
)
from sources.openeo.models import OpenEoProcessGraph


def build_lst_graph(
    bbox: GeoBBox,
    time_range: TimeRange | None = None,
    *,
    composite_days: int = 30,
    max_cloud_cover: float = 20,
) -> OpenEoProcessGraph:
    del max_cloud_cover  # S3 LST load_collection does not support max_cloud_cover.
    window = time_range or default_time_range(composite_days=composite_days)
    nodes = merge_graph(
        load_collection_node(
            "load",
            collection_id=SENTINEL3_SLSTR_LST,
            bbox=bbox,
            time_range=window,
            bands=[S3_BAND_LST],
        ),
        reduce_temporal_node("composite", data_node="load", reducer="median"),
        export_ard_node("export", data_node="composite"),
    )
    return build_graph(nodes)
