#!/usr/bin/env python3
import asyncio
import sys

from db.session import ping_database


def main() -> None:
    try:
        asyncio.run(ping_database())
        print("Database connection OK")
    except Exception as exc:
        print(f"Database connection failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
