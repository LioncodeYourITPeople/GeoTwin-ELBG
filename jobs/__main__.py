"""GeoTwin CLI for the portable jobs worker (``vendor.jobs``)."""

from __future__ import annotations

import os
import sys

from geotwin_paths import repo_root


def _bootstrap() -> None:
    root = repo_root()
    if not os.environ.get("GEOTWIN_ROOT"):
        os.environ["GEOTWIN_ROOT"] = str(root)


def main(argv: list[str] | None = None) -> None:
    _bootstrap()
    from vendor.jobs.__main__ import main as vendor_main

    vendor_main()


if __name__ == "__main__":
    main()