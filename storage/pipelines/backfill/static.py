"""Backfill static (non time-series) ingestion graphs."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pipelines._compat  # noqa: F401
import bonobo

from pipelines.backfill.config import BackfillConfig
from pipelines.graphs.eea_stations import get_eea_stations_graph
from pipelines.graphs.eurostat_context import get_eurostat_context_graph
from pipelines.graphs.osm_roads import get_osm_roads_graph
from pipelines.graphs.reference_geodata import get_reference_geodata_graph
from pipelines.graphs.vulnerable_facilities import get_vulnerable_facilities_graph

logger = logging.getLogger(__name__)

_STATIC_GRAPHS: tuple[tuple[str, object], ...] = (
    ("eea_stations", get_eea_stations_graph),
    ("osm_roads", get_osm_roads_graph),
    ("eurostat_context", get_eurostat_context_graph),
    ("reference_geodata", get_reference_geodata_graph),
    ("vulnerable_facilities", get_vulnerable_facilities_graph),
)


@dataclass(frozen=True)
class StaticBackfillResult:
    graphs_run: tuple[str, ...]


def backfill_static_sources(_config: BackfillConfig) -> StaticBackfillResult:
    """Run static ingestion graphs once (reference layers and covariates)."""
    completed: list[str] = []
    for name, builder in _STATIC_GRAPHS:
        logger.info("Running static backfill graph: %s", name)
        bonobo.run(builder())
        completed.append(name)
    return StaticBackfillResult(graphs_run=tuple(completed))
