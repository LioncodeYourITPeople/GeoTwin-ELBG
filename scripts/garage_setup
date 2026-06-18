#!/usr/bin/env python3
"""Expose the Garage media bucket as a public website (anonymous GET on port 3902)."""

from __future__ import annotations

import os
import subprocess
import sys


def main() -> int:
    bucket = os.getenv("GARAGE_BUCKET", "geotwin-media")
    container = os.getenv("GARAGE_CONTAINER", "geotwin-garage")

    command = [
        "docker",
        "exec",
        container,
        "/garage",
        "bucket",
        "website",
        "--allow",
        bucket,
    ]
    print(f"Running: {' '.join(command)}")
    try:
        subprocess.run(command, check=True)
    except FileNotFoundError:
        print("docker command not found", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        print(f"garage bucket website failed with exit code {exc.returncode}", file=sys.stderr)
        return exc.returncode

    web_host = os.getenv("GARAGE_WEB_HOST", f"{bucket}.web.garage.localhost")
    web_port = os.getenv("GARAGE_WEB_PORT", "3902")
    print(f"Public website access enabled for bucket '{bucket}'.")
    print(f"Objects are served at: http://{web_host}:{web_port}/<object-key>")
    print("For local browsers, add to /etc/hosts:")
    print(f"  127.0.0.1 {web_host}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
