#!/usr/bin/env python3
"""Full-stack HTTP smoke checks against a running GeoTwin REST API.

Usage:
  # With local API already up (make infra.up && make migrate && make dev.backend):
  python scripts/smoke_stack.py

  # Against a remote / staging host:
  SMOKE_BASE_URL=https://api.example.com python scripts/smoke_stack.py

  # Require Garage + Scorpio healthy (full local infra profile):
  SMOKE_STRICT_INFRA=1 python scripts/smoke_stack.py
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


DEFAULT_BASE = "http://127.0.0.1:8000"
TIMEOUT_S = float(os.getenv("SMOKE_TIMEOUT_S", "10"))


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str


def _get(url: str) -> tuple[int, Any, float]:
    import time

    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            body = resp.read()
            elapsed_ms = (time.perf_counter() - started) * 1000
            content_type = resp.headers.get("Content-Type", "")
            if "json" in content_type or body[:1] in (b"{", b"["):
                payload: Any = json.loads(body.decode("utf-8"))
            else:
                payload = body.decode("utf-8", errors="replace")[:200]
            return resp.status, payload, elapsed_ms
    except urllib.error.HTTPError as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000
        try:
            payload = json.loads(exc.read().decode("utf-8"))
        except Exception:
            payload = {"error": str(exc)}
        return exc.code, payload, elapsed_ms


def _ok_status(value: str, *, allow_unavailable: bool) -> bool:
    if value == "ok":
        return True
    if allow_unavailable and value in {"not_configured", "unavailable"}:
        return True
    return False


def run_checks(base: str, *, strict_infra: bool) -> list[CheckResult]:
    results: list[CheckResult] = []
    allow_side = not strict_infra

    # --- /health (fast liveness) ---
    try:
        code, payload, ms = _get(f"{base}/health")
        if code != 200 or not isinstance(payload, dict):
            results.append(
                CheckResult("GET /health", False, f"HTTP {code} ({ms:.0f}ms)")
            )
        else:
            top_ok = payload.get("status") == "ok"
            db_ok = payload.get("database") == "ok"
            catalog_ok = payload.get("catalog") == "ok"
            map_ok = payload.get("map_layers") == "ok"
            garage_ok = _ok_status(
                str(payload.get("garage", "")), allow_unavailable=allow_side
            )
            scorpio_ok = _ok_status(
                str(payload.get("scorpio", "")), allow_unavailable=allow_side
            )
            ok = all((top_ok, db_ok, catalog_ok, map_ok, garage_ok, scorpio_ok))
            results.append(
                CheckResult(
                    "GET /health",
                    ok,
                    (
                        f"{ms:.0f}ms db={payload.get('database')} "
                        f"garage={payload.get('garage')} scorpio={payload.get('scorpio')} "
                        f"catalog={payload.get('catalog')} map={payload.get('map_layers')}"
                    ),
                )
            )
    except Exception as exc:
        results.append(CheckResult("GET /health", False, str(exc)))

    endpoints: list[tuple[str, str, Callable[[Any], bool]]] = [
        (
            "GET /catalog.jsonld",
            f"{base}/catalog.jsonld",
            lambda p: isinstance(p, dict) and ("@graph" in p or "@id" in p or "dataset" in str(p).lower() or len(p) > 0),
        ),
        (
            "GET /api/catalog/datasets",
            f"{base}/api/catalog/datasets",
            lambda p: isinstance(p, dict) and int(p.get("total", 0) or len(p.get("items", []))) >= 1,
        ),
        (
            "GET /api/open/map/layers",
            f"{base}/api/open/map/layers",
            lambda p: isinstance(p, dict) and int(p.get("total", 0) or len(p.get("items", []))) >= 1,
        ),
        (
            "GET /api/open/ldes",
            f"{base}/api/open/ldes",
            lambda p: p is not None,
        ),
        (
            "GET /api/open/ldes/sentinel",
            f"{base}/api/open/ldes/sentinel",
            lambda p: isinstance(p, dict),
        ),
        (
            "GET /api/open/ldes/indicators",
            f"{base}/api/open/ldes/indicators",
            lambda p: isinstance(p, dict),
        ),
    ]

    for name, url, predicate in endpoints:
        try:
            code, payload, ms = _get(url)
            ok = code == 200 and predicate(payload)
            detail = f"HTTP {code} ({ms:.0f}ms)"
            if isinstance(payload, dict) and "total" in payload:
                detail += f" total={payload.get('total')}"
            results.append(CheckResult(name, ok, detail))
        except Exception as exc:
            results.append(CheckResult(name, False, str(exc)))

    # Optional Keycloak probe (does not fail smoke unless SMOKE_REQUIRE_KEYCLOAK=1)
    kc = os.getenv("SMOKE_KEYCLOAK_URL", "http://127.0.0.1:8080").rstrip("/")
    require_kc = os.getenv("SMOKE_REQUIRE_KEYCLOAK", "").lower() in {"1", "true", "yes"}
    try:
        code, _, ms = _get(f"{kc}/realms/nestos")
        ok = code == 200
        results.append(
            CheckResult(
                "GET Keycloak /realms/nestos",
                ok if require_kc else True,
                f"HTTP {code} ({ms:.0f}ms)" + ("" if require_kc or ok else " (optional)"),
            )
        )
        if not require_kc and not ok:
            results[-1] = CheckResult(
                results[-1].name,
                True,
                f"HTTP {code} ({ms:.0f}ms) — optional, skipped failure",
            )
    except Exception as exc:
        if require_kc:
            results.append(CheckResult("GET Keycloak /realms/nestos", False, str(exc)))
        else:
            results.append(
                CheckResult(
                    "GET Keycloak /realms/nestos",
                    True,
                    f"unreachable ({exc}) — optional",
                )
            )

    return results


def main() -> int:
    base = os.getenv("SMOKE_BASE_URL", DEFAULT_BASE).rstrip("/")
    strict = os.getenv("SMOKE_STRICT_INFRA", "").lower() in {"1", "true", "yes"}
    print(f"Smoke base URL: {base}")
    print(f"Strict infra (Garage+Scorpio): {strict}")
    print()

    results = run_checks(base, strict_infra=strict)
    failed = 0
    for item in results:
        mark = "OK" if item.ok else "FAIL"
        if not item.ok:
            failed += 1
        print(f"[{mark}] {item.name}: {item.detail}")

    print()
    if failed:
        print(f"{failed} check(s) failed.", file=sys.stderr)
        return 1
    print("All smoke checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
