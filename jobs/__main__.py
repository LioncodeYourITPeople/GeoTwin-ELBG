"""Thin CLI for the portable jobs kit.

Usage::

    python -m jobs worker          # start the Procrastinate worker
    python -m jobs schema          # apply Procrastinate schema
"""

from __future__ import annotations

import argparse
import importlib
import os
import sys


def _load_app() -> procrastinate.App:  # type: ignore[name-defined]
    """Load the twin-specific Procrastinate app from ``JOBS_APP``."""
    import procrastinate  # noqa: F811 – lazy to avoid import at module level

    entry = os.getenv("JOBS_APP", "tasks.app:app")
    module_path, attr = entry.split(":", 1)
    mod = importlib.import_module(module_path)
    obj = getattr(mod, attr)
    # Support the lazy get_app() factory pattern
    if callable(obj) and not isinstance(obj, procrastinate.App):
        return obj()
    return obj


def cmd_worker(args: argparse.Namespace) -> None:
    """Start the Procrastinate worker."""
    import procrastinate  # noqa: F811

    app = _load_app()
    queues: list[str] = args.queues or []
    app.run_worker(queues=queues or None, concurrency=args.concurrency)


def cmd_schema(args: argparse.Namespace) -> None:
    """Apply the Procrastinate schema."""
    from jobs.schema import apply_schema

    app = _load_app()
    apply_schema(app)
    print("Procrastinate schema applied.")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m jobs",
        description="Portable Procrastinate job-queue CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    w = sub.add_parser("worker", help="Start the Procrastinate worker")
    w.add_argument("-q", "--queues", nargs="*", default=[], help="Queues to consume (default: all)")
    w.add_argument("-c", "--concurrency", type=int, default=1, help="Worker concurrency")

    sub.add_parser("schema", help="Apply Procrastinate schema to the database")

    args = parser.parse_args()
    {"worker": cmd_worker, "schema": cmd_schema}[args.command](args)


if __name__ == "__main__":
    main()
