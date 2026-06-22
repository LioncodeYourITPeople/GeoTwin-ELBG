"""Scorpio NGSI-LD entity locations → PostGIS for GeoServer WFS."""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

from pipelines.nodes.sync_scorpio_locations import sync_scorpio_locations


def get_scorpio_to_postgis_graph() -> bonobo.Graph:
    return bonobo.Graph(sync_scorpio_locations)
