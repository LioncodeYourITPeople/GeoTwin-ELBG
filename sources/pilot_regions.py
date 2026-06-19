"""Shared pilot municipality regions for spatial data ingestion."""

from __future__ import annotations

from dataclasses import dataclass

from broker.extensions import CountryCode, PilotCase
from sources.models import GeoBBox

# Nestos (GR) + Sandanski (BG) cross-border pilot extent (west, south, east, north).
PILOT_BBOX = GeoBBox(west=23.0, south=41.0, east=25.0, north=41.7)


@dataclass(frozen=True, slots=True)
class PilotRegion:
    region_id: str
    municipality: str
    pilot_case: PilotCase
    country_code: CountryCode
    bbox: GeoBBox


PILOT_REGIONS: tuple[PilotRegion, ...] = (
    PilotRegion(
        region_id="nestos",
        municipality="Nestos",
        pilot_case=PilotCase.NESTOS,
        country_code=CountryCode.GR,
        bbox=GeoBBox(west=24.55, south=41.05, east=24.85, north=41.25),
    ),
    PilotRegion(
        region_id="sandanski",
        municipality="Sandanski",
        pilot_case=PilotCase.SANDANSKI,
        country_code=CountryCode.BG,
        bbox=GeoBBox(west=23.15, south=41.50, east=23.40, north=41.65),
    ),
)

PILOT_COUNTRY_CODES: tuple[str, ...] = ("GR", "BG")
