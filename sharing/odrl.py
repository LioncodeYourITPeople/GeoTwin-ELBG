"""Load and evaluate ODRL 2.2 policy templates from catalog/policies."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from sharing.models import OdrlConstraint, OdrlPolicySummary

POLICIES_DIR = Path(__file__).resolve().parents[1] / "catalog" / "policies"

_DURATION_RE = re.compile(r"^P(\d+)D$", re.IGNORECASE)


def _parse_duration_days(value: str | None) -> int:
    if not value:
        return 90
    match = _DURATION_RE.match(value.strip())
    if match:
        return int(match.group(1))
    return 90


def _constraint_fields(raw: dict[str, Any]) -> OdrlConstraint:
    return OdrlConstraint(
        left_operand=str(raw.get("leftOperand", "")),
        operator=str(raw.get("operator", "")),
        right_operand=str(raw.get("rightOperand", "")),
    )


@lru_cache
def list_policy_ids() -> tuple[str, ...]:
    if not POLICIES_DIR.is_dir():
        return ()
    return tuple(sorted(path.stem for path in POLICIES_DIR.glob("*.jsonld")))


def load_policy(policy_id: str) -> dict[str, Any]:
    path = POLICIES_DIR / f"{policy_id}.jsonld"
    if not path.is_file():
        raise FileNotFoundError(f"ODRL policy not found: {policy_id}")
    return json.loads(path.read_text(encoding="utf-8"))


def summarize_policy(policy_id: str) -> OdrlPolicySummary:
    document = load_policy(policy_id)
    permissions = document.get("permission", [])
    if not isinstance(permissions, list):
        permissions = [permissions]

    constraints: list[OdrlConstraint] = []
    purpose: str | None = None
    allowed_roles: list[str] = []
    duration_days = 90

    for permission in permissions:
        if not isinstance(permission, dict):
            continue
        for raw in permission.get("constraint", []) or []:
            if not isinstance(raw, dict):
                continue
            constraint = _constraint_fields(raw)
            constraints.append(constraint)
            if constraint.left_operand == "odrl:purpose":
                purpose = constraint.right_operand
            if constraint.left_operand == "geotwin:role":
                allowed_roles.append(constraint.right_operand)
            if constraint.left_operand == "odrl:elapsedTime":
                duration_days = _parse_duration_days(constraint.right_operand)

    return OdrlPolicySummary(
        policy_id=policy_id,
        duration_days=duration_days,
        purpose=purpose,
        allowed_roles=allowed_roles,
        constraints=constraints,
    )


def build_odrl_offer(
    *,
    policy_id: str,
    dataset_id: str,
    provider_pilot: str,
    consumer_pilot: str,
    purpose: str,
) -> dict[str, Any]:
    """Materialize an ODRL Offer for a share request."""
    summary = summarize_policy(policy_id)
    return {
        "@context": {
            "odrl": "http://www.w3.org/ns/odrl/2/",
            "geotwin": "https://geotwin.local/vocab/",
        },
        "@type": "odrl:Offer",
        "uid": f"offer:{dataset_id}:{consumer_pilot}",
        "profile": load_policy(policy_id).get("profile"),
        "permission": [
            {
                "@type": "odrl:Permission",
                "action": "odrl:read",
                "target": dataset_id,
                "assignee": f"geotwin:pilot:{consumer_pilot}",
                "constraint": [
                    {
                        "@type": "odrl:Constraint",
                        "leftOperand": "geotwin:providerPilot",
                        "operator": "odrl:eq",
                        "rightOperand": provider_pilot,
                    },
                    {
                        "@type": "odrl:Constraint",
                        "leftOperand": "geotwin:consumerPilot",
                        "operator": "odrl:eq",
                        "rightOperand": consumer_pilot,
                    },
                    {
                        "@type": "odrl:Constraint",
                        "leftOperand": "odrl:purpose",
                        "operator": "odrl:eq",
                        "rightOperand": purpose,
                    },
                    {
                        "@type": "odrl:Constraint",
                        "leftOperand": "odrl:elapsedTime",
                        "operator": "odrl:lteq",
                        "rightOperand": f"P{summary.duration_days}D",
                    },
                ],
            }
        ],
    }


def policy_uri(policy_id: str) -> str:
    return f"https://geotwin.local/policies/{policy_id}"
