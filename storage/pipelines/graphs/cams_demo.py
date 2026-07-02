"""CAMS demo ingestion graph: ADS extract → NGSI-LD transform → multi-target load."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.extract import extract_cams_ingestion_rows
from pipelines.nodes.load import load_cams_entity
from pipelines.nodes.transform import transform_cams_ingestion_row


def get_cams_demo_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_cams_ingestion_rows,
        transform_cams_ingestion_row,
        load_cams_entity,
    )
