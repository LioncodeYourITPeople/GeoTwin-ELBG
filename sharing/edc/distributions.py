"""Protected distribution URLs for EDC HttpData assets and transfer credentials."""

from __future__ import annotations

from catalog.dcat import DistributionKind, get_dataset
from sharing.edc.settings import get_edc_settings


def protected_api_distribution(dataset_id: str) -> tuple[str, str] | None:
    """Return ``(distribution_id, absolute_url)`` for the dataset's protected API distribution."""
    dataset = get_dataset(dataset_id)
    if dataset is None:
        return None
    base = get_edc_settings().api_public_url
    for distribution in dataset.distributions:
        if distribution.kind == DistributionKind.PROTECTED_API:
            url = (
                f"{base}/api/sharing/datasets/"
                f"{dataset_id}/distribution/{distribution.id}"
            )
            return distribution.id, url
    return None