"""Eurostat demographic context ingestion: extract → sidecar → Garage."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.extract_eurostat import extract_eurostat_context
from pipelines.nodes.load_sidecars import load_eurostat_sidecar
from pipelines.nodes.transform_eurostat import transform_eurostat_context


def get_eurostat_context_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_eurostat_context,
        transform_eurostat_context,
        load_eurostat_sidecar,
    )
