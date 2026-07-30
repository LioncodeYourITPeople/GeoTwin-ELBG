"""Extract nodes — Eurostat demographic context for pilot municipalities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from broker.extensions import CountryCode, PilotCase

from pipelines.async_bridge import run_async
from pipelines.config import get_pipeline_settings
from sources.eurostat import eurostat_is_configured, get_dataset
from sources.pilot_regions import PILOT_REGIONS


@dataclass(frozen=True)
class EurostatContextReading:
    region_id: str
    municipality: str
    pilot_case: PilotCase
    country_code: CountryCode
    dataset: str
    dimensions: dict[str, list[str]]
    values: dict[str, float | int | str | None]
    raw: dict[str, Any]


_COUNTRY_FILTERS = {
    CountryCode.GR: {"geo": "EL"},
    CountryCode.BG: {"geo": "BG"},
}


def _fetch_country_context(region) -> EurostatContextReading:
    settings = get_pipeline_settings()
    observation = run_async(
        get_dataset(
            settings.eurostat_dataset,
            filters=_COUNTRY_FILTERS[region.country_code],
        ),
    )
    return EurostatContextReading(
        region_id=region.region_id,
        municipality=region.municipality,
        pilot_case=region.pilot_case,
        country_code=region.country_code,
        dataset=observation.dataset,
        dimensions=observation.dimensions,
        values=observation.values,
        raw=observation.raw,
    )


def extract_eurostat_context() -> EurostatContextReading:
    """Bonobo extract node: yield Eurostat demographic snapshots per pilot country."""
    if not eurostat_is_configured():
        raise RuntimeError("Eurostat client is not configured (set EUROSTAT_BASE_URL)")

    for region in PILOT_REGIONS:
        yield _fetch_country_context(region)
