"""Stub graph for future openEO / Sentinel-2 / Sentinel-5P ingestion.

Planned flow:
  Extract — openEO batch job results (Copernicus Data Space)
  Transform — COG/metadata normalization
  Load — Garage bucket prefix ``pipelines/sentinel/``
"""

import pipelines._compat  # noqa: F401 — Bonobo on Python 3.12
import bonobo

_STUB_MESSAGE = (
    "Sentinel/openEO ingestion is not implemented yet. "
    "Replace this stub with openEO extract nodes."
)


def _sentinel_stub_node() -> dict[str, str]:
    print(_STUB_MESSAGE)
    yield {"status": "not_implemented", "message": _STUB_MESSAGE}


def get_sentinel_openeo_graph() -> bonobo.Graph:
    return bonobo.Graph(_sentinel_stub_node)
