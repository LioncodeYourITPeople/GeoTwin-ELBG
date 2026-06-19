#!/usr/bin/env python3
import asyncio
import sys

from broker.service import ping_broker


def main() -> None:
    try:
        asyncio.run(ping_broker())
        print("Scorpio NGSI-LD broker connection OK")
    except Exception as exc:
        print(f"Scorpio broker connection failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
