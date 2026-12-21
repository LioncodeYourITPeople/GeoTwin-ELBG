"""Dev smoke: request a contract negotiation from the configured peer stub."""

from __future__ import annotations

import asyncio
import json
import sys

from catalog.dcat import get_dataset
from sharing.edc.client import EdcClientError, EdcManagementClient
from sharing.edc.policy_map import odrl_to_edc_policy
from sharing.edc.catalog_datasets import first_restricted_dataset_for_owner
from sharing.edc.settings import asset_id_for_dataset, get_edc_settings, load_repo_dotenv


async def _run() -> dict:
    load_repo_dotenv()
    settings = get_edc_settings()
    if not settings.enabled:
        raise EdcClientError("EDC bridge is disabled (EDC_ENABLED=false)")
    config_err = settings.configuration_error()
    if config_err:
        raise EdcClientError(config_err)

    peer = settings.peer_participant_id or "sandanski"
    dataset_id = first_restricted_dataset_for_owner(peer)
    if dataset_id is None:
        raise EdcClientError(f"No restricted DCAT dataset found for peer pilot {peer}")

    dataset = get_dataset(dataset_id)
    policy_id = (dataset.policy_id if dataset else None) or "cross-pilot-municipal"
    asset_id = asset_id_for_dataset(dataset_id)
    policy = odrl_to_edc_policy(policy_id)
    peer_address = settings.peer_protocol_url or ""
    if not peer_address:
        raise EdcClientError("EDC_PEER_PROTOCOL_URL is not set")

    client = EdcManagementClient(settings)
    return await client.create_contract_negotiation(
        asset_id=asset_id,
        counterparty_id=peer,
        counterparty_address=peer_address,
        policy=policy,
    )


def main() -> int:
    try:
        result = asyncio.run(_run())
    except EdcClientError as exc:
        print(f"negotiate-dev failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())