"""CLI entry point for Bonobo ETL graphs."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.graphs.cams_demo import get_cams_demo_graph
from pipelines.graphs.sentinel_openeo import get_sentinel_openeo_graph

GRAPH_BUILDERS: dict[str, Callable[[], bonobo.Graph]] = {
    "cams_demo": get_cams_demo_graph,
    "sentinel_openeo": get_sentinel_openeo_graph,
}


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run GeoTwin Bonobo ETL graphs")
    parser.add_argument(
        "graph",
        choices=sorted(GRAPH_BUILDERS.keys()),
        help="Pipeline graph to execute",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    graph = GRAPH_BUILDERS[args.graph]()
    bonobo.run(graph)
    return 0


if __name__ == "__main__":
    sys.exit(main())
