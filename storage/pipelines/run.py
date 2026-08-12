"""CLI entry point for Bonobo ETL graphs."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.graphs.cams_air_quality import get_cams_air_quality_graph
from pipelines.graphs.cams_demo import get_cams_demo_graph
from pipelines.graphs.cams_weather import get_cams_weather_graph
from pipelines.graphs.dem_openeo import get_dem_openeo_graph
from pipelines.graphs.eea_measurements import get_eea_measurements_graph
from pipelines.graphs.eea_stations import get_eea_stations_graph
from pipelines.graphs.eurostat_context import get_eurostat_context_graph
from pipelines.graphs.osm_roads import get_osm_roads_graph
from pipelines.graphs.reference_geodata import get_reference_geodata_graph
from pipelines.graphs.scorpio_to_postgis import get_scorpio_to_postgis_graph
from pipelines.graphs.sentinel_catalog import get_sentinel_catalog_graph
from pipelines.graphs.sentinel_openeo import get_sentinel_openeo_graph
from pipelines.graphs.vulnerable_facilities import get_vulnerable_facilities_graph

GRAPH_BUILDERS: dict[str, Callable[[], bonobo.Graph]] = {
    "cams_air_quality": get_cams_air_quality_graph,
    "cams_weather": get_cams_weather_graph,
    "cams_demo": get_cams_demo_graph,
    "eea_stations": get_eea_stations_graph,
    "eea_measurements": get_eea_measurements_graph,
    "vulnerable_facilities": get_vulnerable_facilities_graph,
    "osm_roads": get_osm_roads_graph,
    "eurostat_context": get_eurostat_context_graph,
    "sentinel_catalog": get_sentinel_catalog_graph,
    "sentinel_openeo": get_sentinel_openeo_graph,
    "dem_openeo": get_dem_openeo_graph,
    "reference_geodata": get_reference_geodata_graph,
    "scorpio_to_postgis": get_scorpio_to_postgis_graph,
}

# cams_demo is a convenience combined graph; scheduled/all runs use the split graphs.
ALL_GRAPHS = (
    "cams_air_quality",
    "cams_weather",
    "eea_stations",
    "eea_measurements",
    "vulnerable_facilities",
    "osm_roads",
    "eurostat_context",
    "sentinel_catalog",
    "sentinel_openeo",
    "dem_openeo",
    "reference_geodata",
    "scorpio_to_postgis",
)

# Runnable but not part of ``all`` / cron (avoids double-ingesting CAMS).
CONVENIENCE_GRAPHS = ("cams_demo",)


def list_graph_names() -> tuple[str, ...]:
    """Return runnable graph names, including the ``all`` alias."""
    return ("all",) + ALL_GRAPHS + CONVENIENCE_GRAPHS


def run_graph(graph_name: str) -> None:
    """Execute one pipeline graph or every ingestion graph when ``graph_name`` is ``all``."""
    if graph_name not in set(GRAPH_BUILDERS) | {"all"}:
        raise ValueError(f"Unknown pipeline graph: {graph_name}")

    graphs = ALL_GRAPHS if graph_name == "all" else (graph_name,)
    for name in graphs:
        bonobo.run(GRAPH_BUILDERS[name]())


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run GeoTwin Bonobo ETL graphs")
    parser.add_argument(
        "graph",
        choices=sorted(set(GRAPH_BUILDERS.keys()) | {"all"}),
        help="Pipeline graph to execute (or 'all' to run every ingestion graph)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    run_graph(args.graph)
    return 0


if __name__ == "__main__":
    sys.exit(main())
