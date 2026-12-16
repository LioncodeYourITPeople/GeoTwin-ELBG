"""Bootstrap EDC assets and contract definitions from DCAT catalog."""

from __future__ import annotations

import logging
from typing import Any

from catalog.dcat import AccessLevel, get_dataset
from sharing.edc.client import EdcClientError, EdcManagementClient
from sharing.edc.policy_map import odrl_to_edc_policy
from sharing.edc.settings import asset_id_for_dataset, get_edc_settings, municipal_dataset_ids

logger = logging.getLogger(__name__)


def _protected_distribution_url(dataset_id: str) -> str | None:
    from catalog.dcat import DistributionKind

    dataset = get_dataset(dataset_id)
    if dataset is None:
        return None
    for distribution in dataset.distributions:
        if distribution.kind == DistributionKind.PROTECTED_API:
            settings = get_edc_settings()
            return (
                f"{settings.api_public_url}/api/sharing/datasets/"
                f"{dataset_id}/distribution/{distribution.id}"
            )
    return None


async def sync_municipal_catalog() -> list[dict[str, Any]]:
    settings = get_edc_settings()
    if not settings.is_bootstrap_ready():
        missing = ", ".join(settings.missing_for_bootstrap())
        raise EdcClientError(f"EDC bootstrap is not configured (set in .env): {missing}")

    client = EdcManagementClient(settings)
    results: list[dict[str, Any]] = []

    for dataset_id in sorted(municipal_dataset_ids()):
        dataset = get_dataset(dataset_id)
        if dataset is None or dataset.access_level != AccessLevel.RESTRICTED:
            continue
        if not dataset.owner_pilot or not settings.owns_dataset_pilot(dataset.owner_pilot):
            logger.info("skip EDC asset %s (not owned by participant %s)", dataset_id, settings.participant_id)
            continue

        asset_id = asset_id_for_dataset(dataset_id)
        base_url = _protected_distribution_url(dataset_id)
        if not base_url:
            logger.warning("no protected distribution for dataset %s", dataset_id)
            continue

        await client.upsert_asset(
            asset_id,
            name=dataset.title or dataset_id,
            description=dataset.description or "",
            http_base_url=base_url,
        )

        policy_id = dataset.policy_id or "cross-pilot-municipal"
        policy = odrl_to_edc_policy(policy_id)
        def_id = f"{asset_id}:contractdef"
        await client.upsert_contract_definition(
            def_id,
            asset_id=asset_id,
            access_policy=policy,
            contract_policy=policy,
        )
        results.append({"dataset_id": dataset_id, "asset_id": asset_id, "contract_definition_id": def_id})

    return results

