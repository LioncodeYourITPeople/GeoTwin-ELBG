"""REST-facing data health builder."""

from __future__ import annotations

import asyncio
import logging

from broker.historization import air_quality_kpis_by_pilot
from ml.data_health import DataHealthReport, build_data_health_report
from ml.whatif.readiness import check_scenario_readiness
from sqlalchemy.ext.asyncio import AsyncSession

from auth.pilot_scope import allowed_pilot_cases
from auth.models import User

logger = logging.getLogger(__name__)


async def _historized_aq_counts(
    session: AsyncSession,
    pilot_cases: tuple[str, ...],
) -> dict[str, int]:
    if not pilot_cases:
        return {}

    try:
        aq_kpis = await air_quality_kpis_by_pilot(
            session,
            pilot_cases=pilot_cases,
            days=90,
        )
    except Exception:
        logger.exception("Failed to load historized air-quality counts for data health")
        return {pilot: 0 for pilot in pilot_cases}

    aq_counts = {
        pilot: int(kpis.get("observations") or 0)
        for pilot, kpis in aq_kpis.items()
    }
    for pilot in pilot_cases:
        aq_counts.setdefault(pilot, 0)
    return aq_counts


async def build_platform_data_health(
    session: AsyncSession,
    user: User,
) -> DataHealthReport:
    """Build a data health report scoped to the user's pilot cases."""
    pilot_cases = tuple(allowed_pilot_cases(user))
    readiness, aq_counts = await asyncio.gather(
        asyncio.to_thread(
            check_scenario_readiness,
            skip_live_inference=True,
        ),
        _historized_aq_counts(session, pilot_cases),
    )

    return build_data_health_report(
        readiness=readiness,
        aq_counts_by_pilot=aq_counts,
        pilot_cases=pilot_cases,
    )
