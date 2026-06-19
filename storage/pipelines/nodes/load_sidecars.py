"""Load helpers for non-NGSI sidecar payloads."""

from pipelines.config import get_pipeline_settings
from pipelines.nodes.load import LoadResult, load_sidecar


def load_osm_sidecar(payload: dict) -> LoadResult:
    settings = get_pipeline_settings()
    return load_sidecar(
        payload,
        prefix=settings.osm_sidecar_prefix,
        local_id=str(payload["localId"]),
    )


def load_eurostat_sidecar(payload: dict) -> LoadResult:
    settings = get_pipeline_settings()
    return load_sidecar(
        payload,
        prefix=settings.eurostat_sidecar_prefix,
        local_id=str(payload["localId"]),
    )


def load_sentinel_sidecar(payload: dict) -> LoadResult:
    settings = get_pipeline_settings()
    return load_sidecar(
        payload,
        prefix=settings.sentinel_sidecar_prefix,
        local_id=str(payload["localId"]),
    )
