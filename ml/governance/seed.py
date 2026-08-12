"""Seed demo proposals for pilot review workflow testing."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from ml.data.async_bridge import run_with_db
from ml.governance.proposals import build_transparency, create_proposal

logger = logging.getLogger(__name__)

DEMO_SOURCE_PREFIX = "demo"


@dataclass(frozen=True, slots=True)
class DemoProposalSpec:
    key: str
    source_type: str
    pilot_case: str
    title: str
    summary: str
    source_payload: dict[str, Any]
    transparency: dict[str, Any]


def _demo_specs() -> list[DemoProposalSpec]:
    now = datetime.now(UTC).isoformat()
    return [
        DemoProposalSpec(
            key="risk-alert-nestos",
            source_type="inference_alert",
            pilot_case="nestos",
            title="Risk alert: PM2.5 threshold breach — Nestos",
            summary=(
                "PM2.5 value 48.2 exceeds threshold 35.0 (high risk). "
                "Demo proposal for human oversight review."
            ),
            source_payload={
                "pilot_case": "nestos",
                "pollutant": "pm25",
                "value": 48.2,
                "threshold": 35.0,
                "risk_level": "high",
                "source": "lstm-forecast",
                "municipality": "Nestos",
                "country_code": "GR",
                "longitude": 24.6917,
                "latitude": 41.0653,
                "observed_at": now,
                "demo": True,
            },
            transparency=build_transparency(
                model_versions={"lstm": "demo-v1", "random_forest": "demo-v1"},
                confidence_level="high",
            ),
        ),
        DemoProposalSpec(
            key="whatif-traffic-nestos",
            source_type="scenario_run",
            pilot_case="nestos",
            title="What-if scenario: Peak-hour traffic reduction",
            summary=(
                "Scenario estimates −12% PM2.5 at 48h horizon if peak traffic is reduced 20%. "
                "Demo proposal for municipal review."
            ),
            source_payload={
                "run_id": f"{DEMO_SOURCE_PREFIX}-scenario-traffic",
                "scenario_name": "Peak-hour traffic reduction",
                "scenario_definition": {
                    "name": "Peak-hour traffic reduction",
                    "description": "Reduce peak traffic 20% in Nestos centre",
                    "interventions": [
                        {"type": "traffic_reduction", "params": {"percent": 20.0}},
                    ],
                },
                "impacts": [
                    {
                        "pilot_case": "nestos",
                        "horizon_hours": 48,
                        "baseline_pm25": 28.4,
                        "scenario_pm25": 25.0,
                        "delta_pm25": -3.4,
                        "delta_pm25_pct": -11.97,
                        "trend": "improving",
                    },
                ],
                "baseline_metrics": {"pm25_mean": 28.4},
                "scenario_metrics": {"pm25_mean": 25.0},
                "model_versions": {"lstm": "demo-v1", "random_forest": "demo-v1"},
                "status": "success",
                "demo": True,
            },
            transparency=build_transparency(
                model_versions={"lstm": "demo-v1", "random_forest": "demo-v1"},
            ),
        ),
        DemoProposalSpec(
            key="sensitivity-policy-levers",
            source_type="sensitivity_study",
            pilot_case="nestos",
            title="Sensitivity recommendation: Urban mobility policy levers",
            summary=(
                "Top policy lever: reduce peak traffic (−14% PM2.5). "
                "Demo ranked recommendations for operator approval."
            ),
            source_payload={
                "study_id": f"{DEMO_SOURCE_PREFIX}-sensitivity-mobility",
                "name": "Urban mobility policy levers",
                "rankings": [
                    {
                        "rank": 1,
                        "factor_id": "traffic_reduction.percent",
                        "label": "Peak traffic reduction",
                        "impact_pm25_pct": -14.2,
                        "direction": "reduces",
                        "confidence": "medium",
                        "impact_intervals": [
                            {
                                "metric": "delta_pm25_pct",
                                "point": -14.2,
                                "lower": -17.8,
                                "upper": -11.0,
                                "level": 0.95,
                                "n_samples": 4,
                                "method": "percentile",
                            },
                        ],
                    },
                    {
                        "rank": 2,
                        "factor_id": "industrial_reduction.percent",
                        "label": "Industrial curtailment on high-AQI days",
                        "impact_pm25_pct": -9.1,
                        "direction": "reduces",
                        "confidence": "medium",
                        "impact_intervals": [
                            {
                                "metric": "delta_pm25_pct",
                                "point": -9.1,
                                "lower": -12.5,
                                "upper": -6.3,
                                "level": 0.95,
                                "n_samples": 4,
                                "method": "percentile",
                            },
                        ],
                    },
                ],
                "quantified_impacts": [],
                "summary": {
                    "headline": "Traffic reduction shows the strongest prescriptive impact on PM2.5.",
                },
                "problem": {"pilot_cases": ["nestos", "sandanski"]},
                "status": "success",
                "demo": True,
            },
            transparency=build_transparency(
                confidence_level="medium",
                confidence_intervals=[
                    {
                        "metric": "delta_pm25_pct",
                        "factor_id": "traffic_reduction.percent",
                        "label": "Peak traffic reduction",
                        "point": -14.2,
                        "lower": -17.8,
                        "upper": -11.0,
                        "level": 0.95,
                    },
                ],
            ),
        ),
    ]


def _source_id(spec: DemoProposalSpec, *, fresh: bool) -> str:
    if fresh:
        return f"{DEMO_SOURCE_PREFIX}:{spec.key}:{uuid.uuid4().hex[:8]}"
    return f"{DEMO_SOURCE_PREFIX}:{spec.key}"


async def seed_demo_proposals(
    session: AsyncSession,
    *,
    fresh: bool = False,
    created_by: User | None = None,
) -> dict[str, list[str]]:
    """Create demo proposals for all three AI source types."""
    created: list[str] = []
    skipped: list[str] = []

    for spec in _demo_specs():
        source_id = _source_id(spec, fresh=fresh)
        proposal = await create_proposal(
            session,
            source_type=spec.source_type,
            source_id=source_id,
            pilot_case=spec.pilot_case,
            title=spec.title,
            summary=spec.summary,
            source_payload=spec.source_payload,
            transparency=spec.transparency,
            created_by=created_by,
        )
        if proposal is None:
            skipped.append(source_id)
        else:
            created.append(proposal.proposal_id)
            logger.info(
                "Seeded demo proposal %s (%s/%s)",
                proposal.proposal_id,
                spec.source_type,
                source_id,
            )

    return {"created": created, "skipped": skipped}


def seed_demo_proposals_sync(
    *,
    fresh: bool = False,
    created_by: User | None = None,
) -> dict[str, list[str]]:
    async def _seed(session: AsyncSession) -> dict[str, list[str]]:
        return await seed_demo_proposals(session, fresh=fresh, created_by=created_by)

    return run_with_db(_seed)
