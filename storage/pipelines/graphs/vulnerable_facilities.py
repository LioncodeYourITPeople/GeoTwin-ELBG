"""Load vulnerable facility POIs into Scorpio and TimescaleDB."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.extract_vulnerable_facilities import extract_vulnerable_facilities
from pipelines.nodes.load import load_vulnerable_facility_entity
from pipelines.nodes.transform_vulnerable_facility import transform_vulnerable_facility


def get_vulnerable_facilities_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_vulnerable_facilities,
        transform_vulnerable_facility,
        load_vulnerable_facility_entity,
    )
