"""Load vulnerable facility POIs into Scorpio and TimescaleDB."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.extract_vulnerable_facilities import extract_vulnerable_facilities
from pipelines.nodes.load import load_eea_entity


def get_vulnerable_facilities_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_vulnerable_facilities,
        load_eea_entity,
    )
