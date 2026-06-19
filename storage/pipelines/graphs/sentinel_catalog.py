"""Sentinel STAC catalog ingestion: CDSE search → metadata sidecar → Garage."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.extract_sentinel import extract_sentinel_catalog
from pipelines.nodes.load_sidecars import load_sentinel_sidecar
from pipelines.nodes.transform_sentinel import transform_sentinel_catalog_item


def get_sentinel_catalog_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_sentinel_catalog,
        transform_sentinel_catalog_item,
        load_sentinel_sidecar,
    )
