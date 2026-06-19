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


def mock_eurostat_context() -> list[EurostatContextReading]:
    return [
        EurostatContextReading(
            region_id="nestos",
            municipality="Nestos",
            pilot_case=PilotCase.NESTOS,
            country_code=CountryCode.GR,
            dataset="demo_r_pjangrp3",
            dimensions={"freq": ["Annual"], "unit": ["Person"], "geo": ["Greece"]},
            values={"0": 125430.0},
            raw={"source": "mock"},
        ),
        EurostatContextReading(
            region_id="sandanski",
            municipality="Sandanski",
            pilot_case=PilotCase.SANDANSKI,
            country_code=CountryCode.BG,
            dataset="demo_r_pjangrp3",
            dimensions={"freq": ["Annual"], "unit": ["Person"], "geo": ["Bulgaria"]},
            values={"0": 28910.0},
            raw={"source": "mock"},
        ),
    ]


_COUNTRY_FILTERS = {
    CountryCode.GR: {"geo": "EL"},
    CountryCode.BG: {"geo": "BG"},
}


def _fetch_country_context(region) -> EurostatContextReading:
    try:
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
    except Exception:
        return next(item for item in mock_eurostat_context() if item.region_id == region.region_id)


def extract_eurostat_context() -> EurostatContextReading:
    """Bonobo extract node: yield Eurostat demographic snapshots per pilot country."""
    settings = get_pipeline_settings()
    if eurostat_is_configured() and not settings.eurostat_use_mock:
        readings = [_fetch_country_context(region) for region in PILOT_REGIONS]
    else:
        readings = mock_eurostat_context()

    for reading in readings:
        yield reading
