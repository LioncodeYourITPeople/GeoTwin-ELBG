"""Extract nodes — Sentinel-2 / Sentinel-5P STAC catalog metadata."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from broker.extensions import CountryCode, PilotCase

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from sources.copernicus import (
    SENTINEL_2_COLLECTION,
    SENTINEL_5P_COLLECTION,
    copernicus_is_configured,
    search_sentinel2,
    search_sentinel5p,
)
from sources.copernicus.models import StacItem
from sources.models import TimeRange
from sources.pilot_regions import PILOT_BBOX


@dataclass(frozen=True)
class SentinelCatalogReading:
    collection: str
    item_id: str
    municipality: str
    pilot_case: PilotCase
    country_code: CountryCode
    datetime: str | None
    bbox: list[float]
    asset_hrefs: dict[str, str]
    properties: dict[str, Any]


def _region_label() -> tuple[str, PilotCase, CountryCode]:
    # Catalog search spans both pilots; attribute to the cross-border extent.
    return "Nestos-Sandanski", PilotCase.NESTOS, CountryCode.GR


def _item_to_reading(collection: str, item: StacItem) -> SentinelCatalogReading:
    municipality, pilot_case, country_code = _region_label()
    return SentinelCatalogReading(
        collection=collection,
        item_id=item.id,
        municipality=municipality,
        pilot_case=pilot_case,
        country_code=country_code,
        datetime=str(item.datetime) if item.datetime is not None else None,
        bbox=item.bbox,
        asset_hrefs={name: asset.href for name, asset in item.assets.items()},
        properties=item.properties,
    )


def mock_sentinel_catalog() -> list[SentinelCatalogReading]:
    municipality, pilot_case, country_code = _region_label()
    return [
        SentinelCatalogReading(
            collection=SENTINEL_2_COLLECTION,
            item_id="S2A_MSIL2A_20240601T092031_N0510_R123_T34TFK_20240601T123456",
            municipality=municipality,
            pilot_case=pilot_case,
            country_code=country_code,
            datetime="2024-06-01T09:20:31Z",
            bbox=PILOT_BBOX.to_stac_bbox(),
            asset_hrefs={"visual": "https://example.invalid/sentinel-2-visual.tif"},
            properties={"eo:cloud_cover": 12.4},
        ),
        SentinelCatalogReading(
            collection=SENTINEL_5P_COLLECTION,
            item_id="S5P_OFFL_L2__NO2____20240601T092031_20240601T105831_12345_01_010000_20240601T130000",
            municipality=municipality,
            pilot_case=pilot_case,
            country_code=country_code,
            datetime="2024-06-01T09:20:31Z",
            bbox=PILOT_BBOX.to_stac_bbox(),
            asset_hrefs={"no2": "https://example.invalid/sentinel-5p-no2.nc"},
            properties={"processing:level": "L2"},
        ),
    ]


def _search_window() -> TimeRange:
    end = datetime.now(UTC)
    start = end - timedelta(days=14)
    return TimeRange(start=start, end=end)


def _fetch_live_catalog() -> list[SentinelCatalogReading]:
    try:
        settings = get_pipeline_settings()
        window = _search_window()
        limit = settings.sentinel_search_limit
        s2 = run_async(search_sentinel2(PILOT_BBOX, window, limit=limit))
        s5p = run_async(search_sentinel5p(PILOT_BBOX, window, limit=limit))
        readings = [
            _item_to_reading(SENTINEL_2_COLLECTION, item) for item in s2.items
        ]
        readings.extend(
            _item_to_reading(SENTINEL_5P_COLLECTION, item) for item in s5p.items
        )
        return readings
    except Exception:
        return mock_sentinel_catalog()


def extract_sentinel_catalog() -> SentinelCatalogReading:
    """Bonobo extract node: yield Sentinel STAC metadata for the pilot bbox."""
    settings = get_pipeline_settings()
    if copernicus_is_configured() and not settings.sentinel_use_mock:
        readings = _fetch_live_catalog()
        if not readings:
            readings = mock_sentinel_catalog()
    else:
        readings = mock_sentinel_catalog()

    for reading in readings:
        yield reading
