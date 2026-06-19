"""Backward-compatible alias for the Sentinel catalog pipeline."""

from pipelines.graphs.sentinel_catalog import get_sentinel_catalog_graph

get_sentinel_openeo_graph = get_sentinel_catalog_graph

__all__ = ["get_sentinel_openeo_graph"]
