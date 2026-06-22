"""Reference geodata ingestion: OSM / EEA / INSPIRE → PostGIS."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.extract_reference_geodata import extract_reference_geodata
from pipelines.nodes.load_postgis_vectors import load_reference_geodata
from pipelines.nodes.transform_reference_geodata import transform_reference_geodata


def get_reference_geodata_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_reference_geodata,
        transform_reference_geodata,
        load_reference_geodata,
    )
