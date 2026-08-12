"""Indicator process graph registry."""

from __future__ import annotations

from collections.abc import Callable

from sources.models import GeoBBox, TimeRange
from sources.openeo.graphs.aerosol import build_aerosol_graph
from sources.openeo.graphs.dem import build_dem_graph
from sources.openeo.graphs.lst import build_lst_graph
from sources.openeo.graphs.ndvi import build_ndvi_graph
from sources.openeo.graphs.no2 import build_no2_graph
from sources.openeo.models import OpenEoProcessGraph

GraphBuilder = Callable[..., OpenEoProcessGraph]

INDICATOR_BUILDERS: dict[str, GraphBuilder] = {
    "ndvi": build_ndvi_graph,
    "no2": build_no2_graph,
    "aerosol": build_aerosol_graph,
    "lst": build_lst_graph,
    "dem": build_dem_graph,
}


def build_indicator_graph(
    indicator: str,
    bbox: GeoBBox,
    time_range: TimeRange | None = None,
    **kwargs: object,
) -> OpenEoProcessGraph:
    builder = INDICATOR_BUILDERS.get(indicator)
    if builder is None:
        supported = ", ".join(sorted(INDICATOR_BUILDERS))
        raise ValueError(f"Unknown indicator {indicator!r}; supported: {supported}")
    return builder(bbox, time_range, **kwargs)  # type: ignore[arg-type]
