"""NDVI process graph — Sentinel-2 L2A (CDSE-compatible)."""

from __future__ import annotations

from sources.models import GeoBBox, TimeRange
from sources.openeo.collections import S2_BAND_NIR, S2_BAND_RED, S2_BAND_SCL, SENTINEL2_L2A
from sources.openeo.graphs.common import (
    build_graph,
    default_time_range,
    export_ard_node,
    load_collection_node,
    mask_scl_nodes,
    merge_graph,
    ndvi_node,
    reduce_temporal_node,
)
from sources.openeo.models import OpenEoProcessGraph


def build_ndvi_graph(
    bbox: GeoBBox,
    time_range: TimeRange | None = None,
    *,
    composite_days: int = 30,
    max_cloud_cover: float = 20,
    spatial_resolution_m: int = 20,
) -> OpenEoProcessGraph:
    """Load S2 + SCL → clear-sky mask → NDVI → temporal median → GeoTIFF."""
    del spatial_resolution_m  # reserved; GeoTwin does not yet use ARD grid resample
    window = time_range or default_time_range(composite_days=composite_days)
    spectral_bands = [S2_BAND_RED, S2_BAND_NIR]
    nodes = merge_graph(
        load_collection_node(
            "load",
            collection_id=SENTINEL2_L2A,
            bbox=bbox,
            time_range=window,
            bands=[*spectral_bands, S2_BAND_SCL],
            max_cloud_cover=max_cloud_cover,
        ),
    )
    scl_nodes, spectral_node = mask_scl_nodes(
        data_node="load",
        spectral_bands=spectral_bands,
    )
    nodes.update(scl_nodes)
    nodes.update(
        merge_graph(
            ndvi_node("index", data_node=spectral_node, nir=S2_BAND_NIR, red=S2_BAND_RED),
            reduce_temporal_node("composite", data_node="index", reducer="median"),
            export_ard_node("export", data_node="composite"),
        ),
    )
    return build_graph(nodes)
