from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PilotSite:
    site_id: str
    municipality: str
    longitude: float
    latitude: float


PILOT_SITES: tuple[PilotSite, ...] = (
    PilotSite(
        site_id="nestos-aq-001",
        municipality="Nestos",
        longitude=24.692,
        latitude=41.129,
    ),
    PilotSite(
        site_id="sandanski-aq-001",
        municipality="Sandanski",
        longitude=23.271,
        latitude=41.567,
    ),
)
