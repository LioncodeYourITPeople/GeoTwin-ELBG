"""DCAT dataset selection for EDC asset bootstrap."""

from __future__ import annotations

from catalog.dcat import AccessLevel, DistributionKind, get_dataset, list_datasets


def restricted_edc_dataset_ids() -> list[str]:
    """Restricted datasets that expose a protected REST distribution (EDC HttpData)."""
    ids: list[str] = []
    for dataset in list_datasets():
        if dataset.access_level != AccessLevel.RESTRICTED:
            continue
        if not any(d.kind == DistributionKind.PROTECTED_API for d in dataset.distributions):
            continue
        ids.append(dataset.id)
    return sorted(ids)


def first_restricted_dataset_for_owner(owner_pilot: str) -> str | None:
    normalized = owner_pilot.strip().lower()
    for dataset_id in restricted_edc_dataset_ids():
        dataset = get_dataset(dataset_id)
        if dataset is None or not dataset.owner_pilot:
            continue
        if dataset.owner_pilot.strip().lower() == normalized:
            return dataset_id
    return None