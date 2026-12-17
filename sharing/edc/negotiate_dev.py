"""Dev smoke: request a contract negotiation from the configured peer stub."""

from __future__ import annotations

import asyncio
import json
import sys

from sharing.edc.client import EdcClientError, EdcManagementClient
from sharing.edc.policy_map import odrl_to_edc_policy
from sharing.edc.settings import asset_id_for_dataset, get_edc_settings, load_repo_dotenv


async def _run() -> dict:
    load_repo_dotenv()
    settings = get_edc_settings()
    if not settings.enabled:
        raise EdcClientError("EDC bridge is disabled (EDC_ENABLED=false)")
    config_err = settings.configuration_error()
    if config_err:
        raise EdcClientError(config_err)

    # Consumer negotiates for peer-owned municipal dataset.
    peer = settings.peer_participant_id or "sandanski"
    if settings.participant_id == "nestos":
        dataset_id = "sandanski-municipal-observations"
    else:
        dataset_id = "nestos-municipal-observations"

    asset_id = asset_id_for_dataset(dataset_id)
    policy = odrl_to_edc_policy("cross-pilot-municipal")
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