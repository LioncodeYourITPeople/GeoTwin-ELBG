#!/usr/bin/env python3
import asyncio
import sys

from files.service import ping_garage


def main() -> None:
    try:
        asyncio.run(ping_garage())
        print("Garage connection OK")
    except Exception as exc:
        print(f"Garage connection failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
