"""Privacy and RoPA helpers for GDPR data-subject endpoints."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from catalog.dcat import load_manifest

_ROPA_PATH = Path(__file__).resolve().parents[3] / "docs" / "legal" / "RoPA-register.yaml"


def load_ropa() -> dict[str, Any]:
    if not _ROPA_PATH.is_file():
        return {"version": "0", "processing_activities": []}
    return yaml.safe_load(_ROPA_PATH.read_text(encoding="utf-8"))


def processing_info_for_user(*, roles: list[str]) -> dict[str, Any]:
    """Return RoPA slice and catalog legal metadata relevant to the caller."""
    ropa = load_ropa()
    manifest = load_manifest()
    is_admin = "admin" in roles

    activities = ropa.get("processing_activities", [])
    if not is_admin:
        activities = [
            a
            for a in activities
            if a.get("id")
            in {
                "auth-rbac",
                "proposal-governance",
                "data-sharing",
                "security-access-audit",
            }
        ]

    datasets = [
        {
            "id": ds.id,
            "title": ds.title,
            "legal_basis": ds.legal_basis,
            "contains_pii": ds.contains_pii,
            "retention_days": ds.retention_days,
            "cross_border": ds.cross_border,
            "ai_generated": ds.ai_generated,
        }
        for ds in manifest.datasets
        if is_admin or ds.access_level.value == "open" or not ds.contains_pii
    ]

    return {
        "controller": ropa.get("controller", {}),
        "processing_activities": activities,
        "datasets": datasets,
        "rights": {
            "export": "/api/privacy/me/export",
            "erasure_request": "/api/privacy/me/erasure-request",
            "immediate_anonymization": "DELETE /api/me",
        },
        "references": {
            "pd1": "/docs/deliverables/PD1-Data-Management-Plan.md",
            "ai_transparency": "/help/ai-transparency",
        },
    }
