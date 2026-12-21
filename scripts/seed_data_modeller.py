#!/usr/bin/env python3
"""Import GeoTwin NGSI-LD schema presets into the EU LDT Data Modeller (Nestos API)."""

from __future__ import annotations

import asyncio
import json
import sys
import time
import urllib.error
import urllib.request

from sources.data_modeller.client import (
    DataModellerClient,
    normalize_json_blob,
)
from sources.data_modeller.config import PRESETS_PATH, get_data_modeller_settings
from sources.exceptions import SourceOperationError


def wait_for_health_sync(base_url: str, timeout_sec: float = 120.0) -> None:
    deadline = time.time() + timeout_sec
    health = f"{base_url.rstrip('/')}/api/v1/health/live"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(health, timeout=3) as resp:
                if resp.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(2)
    raise SystemExit(f"Data Modeller API not healthy at {health}")


async def _seed_async() -> int:
    settings = get_data_modeller_settings()
    base_url = settings.api_url
    wait_for_health_sync(base_url)
    client = DataModellerClient(settings)
    client.ensure_keycloak_proxy()
    token = await client.fetch_access_token()
    presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
    present = {
        ref
        for ref, rows in (await client.schemas_by_reference_name(token=token)).items()
        if rows
    }
    needed = [p for p in presets if p["referenceName"] not in present]
    if needed:
        print(f"Importing {len(needed)} schema preset(s)…")
        print(await client.import_presets(needed, token=token))

    by_ref = await client.schemas_by_reference_name(token=token)
    for preset in presets:
        ref = preset["referenceName"]
        desired = normalize_json_blob(preset["JSON"])
        for row in by_ref.get(ref, []):
            if not row.get("id"):
                continue
            schema_id = str(row["id"])
            current = row.get("JSON")
            if current is None or normalize_json_blob(current) != desired:
                await client.refresh_schema_json(
                    schema_id,
                    preset["JSON"],
                    token=token,
                )
                print(f"Refreshed synth JSON for {ref} ({schema_id[:8]}…).")

    if not needed:
        print(
            "GeoTwin schema presets present; synth JSON refreshed on every row "
            "with a matching referenceName.",
        )
    print("Done.")
    return 0


def main() -> int:
    try:
        return asyncio.run(_seed_async())
    except SourceOperationError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    sys.exit(main())