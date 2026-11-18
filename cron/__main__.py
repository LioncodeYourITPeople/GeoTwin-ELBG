"""GeoTwin CLI for the portable scheduler (``vendor.cron``)."""

from __future__ import annotations

import os
import sys

from geotwin_paths import repo_root


def _bootstrap() -> None:
    root = repo_root()
    os.environ.setdefault("CRON_ROOT_ENV_VAR", "GEOTWIN_ROOT")
    os.environ.setdefault("CRON_BANNER", "GeoTwin ingestion")
    if not os.environ.get("GEOTWIN_ROOT"):
        os.environ["GEOTWIN_ROOT"] = str(root)
    if not os.environ.get("CRON_PYTHONPATH_EXTRA"):
        os.environ["CRON_PYTHONPATH_EXTRA"] = str(root / "storage")
    os.environ.setdefault("CRON_CLI_MODULE", "cron")


def main(argv: list[str] | None = None) -> int:
    _bootstrap()
    from vendor.cron.__main__ import main as vendor_main

    if argv is None:
        argv = sys.argv[1:]
    return vendor_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())