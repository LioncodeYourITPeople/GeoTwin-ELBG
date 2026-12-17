"""Dev smoke: HttpData-style GET of a protected distribution using a transfer JWT."""

from __future__ import annotations

import asyncio
import json
import os
import sys

import httpx

from db.session import AsyncSessionLocal
from sharing.edc.bridge import ping_management
from sharing.edc.settings import get_edc_settings, is_edc_enabled, load_repo_dotenv
from sharing.edc.transfer_credentials import (
    TransferCredentialsError,
    transfer_credentials_for_grant,
)
from sharing.workflow import get_active_grant


async def _pull(grant_id: str) -> dict[str, object]:
    settings = get_edc_settings()
    if not settings.enabled:
        raise TransferCredentialsError("EDC bridge is disabled (EDC_ENABLED=false)")
    config_err = settings.configuration_error()
    if config_err:
        raise TransferCredentialsError(config_err)

    async with AsyncSessionLocal() as session:
        grant = await get_active_grant(session, grant_id)
        if grant is None:
            raise TransferCredentialsError(f"Active grant not found: {grant_id}")
        credentials = transfer_credentials_for_grant(grant)

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            credentials.distribution_url,
            headers={"Authorization": f"Bearer {credentials.transfer_token}"},
        )

    body: object
    try:
        body = response.json()
    except Exception:
        body = response.text[:500]

    item_count = None
    if isinstance(body, dict) and isinstance(body.get("items"), list):
        item_count = len(body["items"])

    summary: dict[str, object] = {
        "grant_id": grant_id,
        "status_code": response.status_code,
        "distribution_url": credentials.distribution_url,
        "item_count": item_count,
    }
    if response.status_code >= 400:
        summary["body"] = body
    return summary


async def _verify() -> dict[str, object]:
    settings = get_edc_settings()
    config_err = settings.configuration_error()
    checks: dict[str, object] = {
        "edc_requested": settings.enabled,
        "edc_configured": is_edc_enabled(),
        "participant_id": settings.participant_id,
        "management_url": settings.management_url,
        "configuration_error": config_err,
        "management_reachable": False,
        "hint": "Run make edc.up && make edc.bootstrap, approve a share grant, then make edc.pull-dev GRANT_ID=<id>",
    }
    if settings.enabled and not config_err:
        checks["management_reachable"] = await ping_management()
    return checks


def main() -> int:
    load_repo_dotenv()
    args = sys.argv[1:]

    if args and args[0] == "verify":
        result = asyncio.run(_verify())
        print(json.dumps(result, indent=2))
        if result.get("configuration_error"):
            print(str(result["configuration_error"]), file=sys.stderr)
            return 1
        if result.get("edc_requested") and result.get("edc_configured") and not result.get(
            "management_reachable"
        ):
            print("EDC management is not reachable.", file=sys.stderr)
            return 1
        return 0

    grant_id = (args[0] if args else os.environ.get("GRANT_ID", "")).strip()
    if not grant_id:
        print("Usage: pull_dev <grant_id> | pull_dev verify | GRANT_ID=... pull_dev", file=sys.stderr)
        return 1

    try:
        result = asyncio.run(_pull(grant_id))
    except TransferCredentialsError as exc:
        print(f"pull-dev failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2, default=str))
    return 0 if int(result.get("status_code", 500)) < 400 else 1


if __name__ == "__main__":
    raise SystemExit(main())