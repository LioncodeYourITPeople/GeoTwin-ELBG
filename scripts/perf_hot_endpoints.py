#!/usr/bin/env python3
"""Latency budgets for hot GeoTwin REST endpoints.

Measures median and max over N samples. Fails if median exceeds the budget.

Usage:
  python scripts/perf_hot_endpoints.py
  PERF_BASE_URL=http://127.0.0.1:8000 PERF_SAMPLES=7 python scripts/perf_hot_endpoints.py
"""

from __future__ import annotations

import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


DEFAULT_BASE = "http://127.0.0.1:8000"
SAMPLES = int(os.getenv("PERF_SAMPLES", "5"))
TIMEOUT_S = float(os.getenv("PERF_TIMEOUT_S", "15"))
WARMUP = os.getenv("PERF_WARMUP", "1").lower() in {"1", "true", "yes"}


@dataclass(frozen=True)
class EndpointBudget:
    name: str
    path: str
    budget_ms: float


def _env_budget(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


def budgets() -> list[EndpointBudget]:
    return [
        EndpointBudget("health", "/health", _env_budget("PERF_BUDGET_HEALTH_MS", 800)),
        EndpointBudget(
            "catalog_datasets",
            "/api/catalog/datasets",
            _env_budget("PERF_BUDGET_CATALOG_MS", 2000),
        ),
        EndpointBudget(
            "map_layers",
            "/api/open/map/layers",
            _env_budget("PERF_BUDGET_MAP_MS", 2000),
        ),
        EndpointBudget(
            "ldes_index",
            "/api/open/ldes",
            _env_budget("PERF_BUDGET_LDES_MS", 2000),
        ),
        EndpointBudget(
            "catalog_jsonld",
            "/catalog.jsonld",
            _env_budget("PERF_BUDGET_JSONLD_MS", 3000),
        ),
    ]


def _timed_get(url: str) -> tuple[int, float]:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            resp.read()
            return resp.status, (time.perf_counter() - started) * 1000
    except urllib.error.HTTPError as exc:
        exc.read()
        return exc.code, (time.perf_counter() - started) * 1000


def measure(url: str, samples: int) -> list[float]:
    times: list[float] = []
    for _ in range(samples):
        code, ms = _timed_get(url)
        if code != 200:
            raise RuntimeError(f"{url} returned HTTP {code}")
        times.append(ms)
    return times


def main() -> int:
    base = os.getenv("PERF_BASE_URL", os.getenv("SMOKE_BASE_URL", DEFAULT_BASE)).rstrip(
        "/"
    )
    print(f"Perf base URL: {base}")
    print(f"Samples per endpoint: {SAMPLES} (warmup={WARMUP})")
    print()

    failed = 0
    rows: list[dict[str, object]] = []

    for item in budgets():
        url = f"{base}{item.path}"
        try:
            if WARMUP:
                code, _ = _timed_get(url)
                if code != 200:
                    raise RuntimeError(f"warmup HTTP {code}")
            times = measure(url, SAMPLES)
            median = statistics.median(times)
            mx = max(times)
            ok = median <= item.budget_ms
            mark = "OK" if ok else "FAIL"
            if not ok:
                failed += 1
            detail = (
                f"median={median:.0f}ms max={mx:.0f}ms budget={item.budget_ms:.0f}ms"
            )
            print(f"[{mark}] {item.name} {item.path}: {detail}")
            rows.append(
                {
                    "name": item.name,
                    "path": item.path,
                    "median_ms": round(median, 1),
                    "max_ms": round(mx, 1),
                    "budget_ms": item.budget_ms,
                    "ok": ok,
                }
            )
        except Exception as exc:
            failed += 1
            print(f"[FAIL] {item.name} {item.path}: {exc}", file=sys.stderr)
            rows.append(
                {
                    "name": item.name,
                    "path": item.path,
                    "error": str(exc),
                    "ok": False,
                }
            )

    out_path = os.getenv("PERF_REPORT_JSON", "").strip()
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump({"base": base, "samples": SAMPLES, "results": rows}, fh, indent=2)
            fh.write("\n")
        print(f"\nWrote report: {out_path}")

    print()
    if failed:
        print(f"{failed} endpoint(s) exceeded budget or failed.", file=sys.stderr)
        return 1
    print("All hot-endpoint budgets met.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
