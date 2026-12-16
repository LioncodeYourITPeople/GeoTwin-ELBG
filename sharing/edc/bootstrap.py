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
    if not settings.is_bootstrap_ready():
        missing = settings.missing_for_bootstrap()
        message = "\n".join(
            [
                "EDC bootstrap failed: missing or disabled configuration.",
                "Set in repo-root .env then re-run `make edc.bootstrap`:",
                *[f"  - {item}" for item in missing],
            ]
        )
        print(message, file=sys.stderr)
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