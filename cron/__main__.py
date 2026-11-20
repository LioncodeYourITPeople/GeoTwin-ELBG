"""GeoTwin CLI for the portable scheduler (``vendor.cron``)."""

from __future__ import annotations

import os
import sys

from geotwin_paths import apply_vendor_env, repo_root


def _bootstrap() -> None:
    apply_vendor_env()
    root = repo_root()
    os.environ.setdefault("CRON_REPO_ENV_KEY", "GEOTWIN_ROOT")
    os.environ.setdefault("CRON_BANNER", "GeoTwin ingestion")
    os.environ.setdefault("CRON_JOBS", "cron.schedules:INGESTION_JOBS")
    os.environ.setdefault("CRON_EXTRA_JOBS", "cron.schedules:GDPR_JOBS")
    os.environ.setdefault("CRON_COMMAND_BUILDER", "cron.commands:build_command")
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