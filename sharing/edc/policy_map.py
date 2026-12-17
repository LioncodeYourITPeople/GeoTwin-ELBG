"""Map GeoTwin ODRL policy summaries to EDC policy objects."""

from __future__ import annotations

from typing import Any

from sharing.models import OdrlPolicySummary
from sharing.odrl import summarize_policy


def odrl_to_edc_policy(
    policy_id: str,
    *,
    purpose: str | None = None,
) -> dict[str, Any]:
    summary = summarize_policy(policy_id)
    effective_purpose = purpose or summary.purpose or "cross-border-research"
    duration = f"P{summary.duration_days}D"
    return {
        "@context": "https://w3id.org/odrl/v2/context.jsonld",
        "@type": "Set",
        "permission": [
            {
                "action": "use",
                "constraint": [
                    {
                        "leftOperand": "purpose",
                        "operator": "eq",
                        "rightOperand": effective_purpose,
                    },
                    {
                        "leftOperand": "contractAgreement",
                        "operator": "eq",
                        "rightOperand": duration,
                    },
                ],
            }
        ],
    }


def contract_policy_for_grant(
    policy_id: str,
    *,
    purpose: str,
    consumer_pilot: str,
) -> dict[str, Any]:
    base = odrl_to_edc_policy(policy_id, purpose=purpose)
    permissions = base.get("permission", [])
    if isinstance(permissions, list) and permissions:
        perm = permissions[0]
        if isinstance(perm, dict):
            constraints = perm.get("constraint", [])
            if isinstance(constraints, list):
                constraints.append(
                    {
                        "leftOperand": "geotwin:consumerPilot",
                        "operator": "eq",
                        "rightOperand": consumer_pilot,
                    }
                )
    return base


def policy_summary(policy_id: str) -> OdrlPolicySummary:
    return summarize_policy(policy_id)