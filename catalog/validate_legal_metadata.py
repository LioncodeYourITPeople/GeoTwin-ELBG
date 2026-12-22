#!/usr/bin/env python3
"""Validate PD1 legal metadata on catalog/datasets.yaml.

Exit codes:
  0 — all datasets have valid legal fields
  1 — validation errors
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORAGE = ROOT / "storage"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(STORAGE))

REQUIRED_FIELDS = (
    "legal_basis",
    "contains_pii",
    "retention_days",
    "cross_border",
    "ai_generated",
)


def validate_legal_metadata(manifest_path: Path | None = None) -> list[str]:
    from catalog.dcat import load_manifest

    errors: list[str] = []
    manifest = load_manifest(manifest_path)

    for dataset in manifest.datasets:
        if not dataset.legal_basis or not str(dataset.legal_basis).strip():
            errors.append(f"{dataset.id}: legal_basis is empty")
        if not isinstance(dataset.contains_pii, bool):
            errors.append(f"{dataset.id}: contains_pii must be bool")
        if dataset.retention_days is not None and (
            not isinstance(dataset.retention_days, int) or dataset.retention_days < 1
        ):
            errors.append(f"{dataset.id}: retention_days must be null or positive int")
        if not isinstance(dataset.cross_border, bool):
            errors.append(f"{dataset.id}: cross_border must be bool")
        if not isinstance(dataset.ai_generated, bool):
            errors.append(f"{dataset.id}: ai_generated must be bool")
        if dataset.contains_pii and dataset.access_level.value == "open":
            errors.append(
                f"{dataset.id}: open datasets must not set contains_pii=true",
            )
        if dataset.model_card is not None:
            if not isinstance(dataset.model_card, dict):
                errors.append(f"{dataset.id}: model_card must be a mapping")
            elif dataset.model_card.get("shap_available") is True:
                # Honesty: only allow true when method/attributions are documented as shipped.
                limitations = dataset.model_card.get("limitations") or []
                if any(
                    isinstance(item, str) and "SHAP feature attributions not yet available" in item
                    for item in limitations
                ):
                    errors.append(
                        f"{dataset.id}: shap_available=true conflicts with 'not yet available' limitation",
                    )
            if not dataset.ai_generated:
                errors.append(f"{dataset.id}: model_card requires ai_generated=true")

    return errors


def main() -> int:
    errors = validate_legal_metadata()
    if errors:
        print("Legal metadata validation failed:")
        for err in errors:
            print(f"  - {err}")
        return 1
    print("Legal metadata OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
