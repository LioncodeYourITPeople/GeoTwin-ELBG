#!/usr/bin/env python3
import asyncio
import sys

from sources.cams import cams_is_configured, ping_cams


def main() -> None:
    if not cams_is_configured():
        print(
            "CAMS is not configured (set CAMS_API_KEY to your ADS personal "
            "access token and ensure the source is enabled)",
            file=sys.stderr,
        )
        sys.exit(1)
    try:
        asyncio.run(ping_cams())
        print("CAMS ADS personal access token verified OK")
    except Exception as exc:
        print(f"CAMS connection failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
