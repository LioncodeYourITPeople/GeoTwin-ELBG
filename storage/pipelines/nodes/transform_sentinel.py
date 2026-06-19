"""Transform nodes — Sentinel STAC metadata to Garage sidecars."""

from datetime import UTC, datetime
from typing import Any

from pipelines.config import get_pipeline_settings
from pipelines.nodes.extract_sentinel import SentinelCatalogReading


def transform_sentinel_catalog_item(reading: SentinelCatalogReading) -> dict[str, Any]:
    """Bonobo transform node: STAC item → JSON sidecar payload."""
    settings = get_pipeline_settings()
    safe_id = reading.item_id.replace("/", "-")
    return {
        "source": "Copernicus Data Space",
        "type": "sentinelCatalogItem",
        "collection": reading.collection,
        "itemId": reading.item_id,
        "municipality": reading.municipality,
        "pilotCase": reading.pilot_case.value,
        "countryCode": reading.country_code.value,
        "datetime": reading.datetime,
        "bbox": reading.bbox,
        "assetHrefs": reading.asset_hrefs,
        "properties": reading.properties,
        "ingestedAt": datetime.now(UTC).isoformat(),
        "sidecarPrefix": settings.sentinel_sidecar_prefix,
        "localId": f"sentinel-{reading.collection}-{safe_id}",
    }
