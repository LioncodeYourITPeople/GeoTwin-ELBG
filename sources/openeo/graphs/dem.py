"""Copernicus DEM GLO-30 process graph via openEO."""

from __future__ import annotations

from datetime import UTC, datetime

from sources.models import GeoBBox, TimeRange
from sources.openeo.collections import COPERNICUS_30, DEM_BAND
from sources.openeo.graphs.common import (
    build_graph,
    export_ard_node,
    load_collection_node,
    merge_graph,
    reduce_temporal_node,
)
from sources.openeo.models import OpenEoProcessGraph


def build_dem_graph(
    bbox: GeoBBox,
    time_range: TimeRange | None = None,
    *,
    composite_days: int = 3650,
    max_cloud_cover: float | None = None,
    spatial_resolution_m: int = 30,
) -> OpenEoProcessGraph:
    """Load COPERNICUS_30 DEM → collapse time → GeoTIFF.

    DEM is effectively static; a wide temporal window + max reduce yields one
    elevation surface per pilot bbox.
    """
    del max_cloud_cover, spatial_resolution_m, composite_days
    window = time_range or TimeRange(
        start=datetime(2011, 1, 1, tzinfo=UTC),
        end=datetime(2020, 12, 31, tzinfo=UTC),
    )
    nodes = merge_graph(
        load_collection_node(
            "load",
            collection_id=COPERNICUS_30,
            bbox=bbox,
            time_range=window,
            bands=[DEM_BAND],
        ),
        reduce_temporal_node("composite", data_node="load", reducer="max"),
        export_ard_node("export", data_node="composite"),
    )
    return build_graph(nodes)
