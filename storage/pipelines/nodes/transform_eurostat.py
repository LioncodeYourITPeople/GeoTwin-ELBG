"""Transform nodes — Eurostat observations to Garage sidecars."""

from datetime import UTC, datetime
from typing import Any

from pipelines.config import get_pipeline_settings
from pipelines.nodes.extract_eurostat import EurostatContextReading


def transform_eurostat_context(reading: EurostatContextReading) -> dict[str, Any]:
    """Bonobo transform node: Eurostat snapshot → JSON sidecar payload."""
    settings = get_pipeline_settings()
    return {
        "source": "Eurostat",
        "type": "demographicContext",
        "regionId": reading.region_id,
        "municipality": reading.municipality,
        "pilotCase": reading.pilot_case.value,
        "countryCode": reading.country_code.value,
        "dataset": reading.dataset,
        "dimensions": reading.dimensions,
        "values": reading.values,
        "raw": reading.raw,
        "ingestedAt": datetime.now(UTC).isoformat(),
        "sidecarPrefix": settings.eurostat_sidecar_prefix,
        "localId": f"eurostat-{reading.region_id}",
    }
