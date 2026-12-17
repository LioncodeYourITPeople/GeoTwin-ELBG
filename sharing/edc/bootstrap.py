"""CLI: python -m sharing.edc.bootstrap"""

from __future__ import annotations

import asyncio
import json
import sys

from sharing.edc.bridge import bootstrap_catalog
from sharing.edc.client import EdcClientError
from sharing.edc.settings import get_edc_settings, load_repo_dotenv


def main() -> int:
    load_repo_dotenv()
    settings = get_edc_settings()
    if not settings.enabled:
        print("EDC bootstrap failed: EDC bridge is disabled (EDC_ENABLED=false)", file=sys.stderr)
        return 1
    config_err = settings.configuration_error()
    if config_err:
        print(f"EDC bootstrap failed: {config_err}", file=sys.stderr)
        return 1
    try:
        results = asyncio.run(bootstrap_catalog())
    except EdcClientError as exc:
        print(f"EDC bootstrap failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"synced": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())