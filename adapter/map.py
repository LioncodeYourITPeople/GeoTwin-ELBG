from __future__ import annotations

from typing import Any, Callable


def mount_map(add: Callable[..., None], map_handlers: Any) -> None:
    add("GET", "map.layers", map_handlers, "list_layers")
    add("GET", "layers.list", map_handlers, "list_layers")
    add("GET", "map.layer", map_handlers, "get_layer")
    add("GET", "map.stations", map_handlers, "stations")
    add("GET", "map.heatmap", map_handlers, "heatmap")
    add("GET", "map.basemap", map_handlers, "basemap", optional=True)
    add("GET", "map.vectors", map_handlers, "vectors")
    add("GET", "map.raster_tile", map_handlers, "raster_tile", optional=True)
