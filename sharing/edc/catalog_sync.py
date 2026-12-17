"""Bootstrap EDC assets and contract definitions from DCAT catalog."""

from __future__ import annotations

import logging
from typing import Any

from catalog.dcat import get_dataset
from sharing.edc.catalog_datasets import restricted_edc_dataset_ids
from sharing.edc.client import EdcClientError, EdcManagementClient
from sharing.edc.policy_map import odrl_to_edc_policy
from sharing.edc.settings import asset_id_for_dataset, get_edc_settings

logger = logging.getLogger(__name__)


def _protected_distribution_url(dataset_id: str) -> str | None:
    from sharing.edc.distributions import protected_api_distribution

    found = protected_api_distribution(dataset_id)
    return found[1] if found else None


async def sync_restricted_catalog() -> list[dict[str, Any]]:
    """Sync all restricted DCAT datasets (with protected API distributions) owned by this participant."""
    settings = get_edc_settings()
    if not settings.enabled:
        raise EdcClientError("EDC bridge is disabled (EDC_ENABLED=false)")
    config_err = settings.configuration_error()
    if config_err:
        raise EdcClientError(config_err)

    client = EdcManagementClient(settings)
    results: list[dict[str, Any]] = []

    for dataset_id in restricted_edc_dataset_ids():
        dataset = get_dataset(dataset_id)
        if dataset is None:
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


async def sync_municipal_catalog() -> list[dict[str, Any]]:
    """Backward-compatible alias (all restricted DCAT datasets, not only municipal observations)."""
    return await sync_restricted_catalog()

