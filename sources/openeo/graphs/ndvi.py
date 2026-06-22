"""NDVI process graph — Sentinel-2 L2A."""

from __future__ import annotations

from sources.models import GeoBBox, TimeRange
from sources.openeo.collections import S2_BAND_NIR, S2_BAND_RED, S2_BAND_SCL, SENTINEL2_L2A
from sources.openeo.graphs.common import (
    aggregate_temporal_node,
    apply_formula_node,
    build_graph,
    default_time_range,
    load_collection_node,
    mask_scl_node,
    merge_graph,
    save_result_node,
)
from sources.openeo.models import OpenEoProcessGraph

# SCL: vegetation, not vegetated, water, unclassified (exclude clouds/shadow/snow)
S2_CLEAR_SCL = [4, 5, 6, 7]


def build_ndvi_graph(
    bbox: GeoBBox,
    time_range: TimeRange | None = None,
    *,
    composite_days: int = 30,
    max_cloud_cover: float = 20,
    spatial_resolution_m: int = 20,
) -> OpenEoProcessGraph:
    window = time_range or default_time_range(composite_days=composite_days)
    nodes = merge_graph(
        load_collection_node(
            "load",
            collection_id=SENTINEL2_L2A,
            bbox=bbox,
            time_range=window,
            bands=[S2_BAND_RED, S2_BAND_NIR, S2_BAND_SCL],
            max_cloud_cover=max_cloud_cover,
        ),
        mask_scl_node(
            "masked",
            data_node="load",
            scl_node="load",
            clear_values=S2_CLEAR_SCL,
        ),
        apply_formula_node(
            "ndvi",
            data_node="masked",
            formula="(B08 - B04) / (B08 + B04)",
        ),
        aggregate_temporal_node("composite", data_node="ndvi", reducer="median"),
        save_result_node("export", data_node="composite"),
    )
    _ = spatial_resolution_m  # reserved for future resample node
    return build_graph(nodes)
