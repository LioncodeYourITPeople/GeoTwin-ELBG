"""Native map layer services (PostGIS vectors and COG raster tiles)."""

from __future__ import annotations

from typing import Any

__all__ = [
    "fetch_vector_geojson",
    "get_map_layer",
    "load_map_registry",
    "render_raster_tile_png",
]


def __getattr__(name: str) -> Any:
    if name in {"get_map_layer", "load_map_registry"}:
        from map.registry import get_map_layer, load_map_registry

        return get_map_layer if name == "get_map_layer" else load_map_registry
    if name == "fetch_vector_geojson":
        from map.vectors import fetch_vector_geojson

        return fetch_vector_geojson
    if name == "render_raster_tile_png":
        from map.raster_tiles import render_raster_tile_png

        return render_raster_tile_png
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
