"""Combined CAMS ingestion (air quality then weather). Prefer the split graphs for cron.

Use ``cams_air_quality`` and ``cams_weather`` so meteorology is not blocked on the
slower ADS air-quality fetch. This graph remains for manual one-shot runs.
"""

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
