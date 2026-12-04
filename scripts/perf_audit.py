#!/usr/bin/env python3
"""One-shot performance audit of the machine running GeoTwin.

Samples the stack while idle, then again while a few concurrent readers hit
every service that answered. Writes JSON and Markdown under .geotwin/perf/.
A missing Docker daemon or a down sidecar is a row in the report, not a
failed command. Set PERF_AUDIT_LOAD=0 to keep the idle sample only.

  python scripts/perf_audit.py
  PERF_AUDIT_SAMPLES=1 PERF_AUDIT_INTERVAL_S=0 python scripts/perf_audit.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import platform
import re
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable


PROBE_TIMEOUT_S = 3.0
_BYTES = re.compile(r"([0-9]*\.?[0-9]+)\s*([A-Za-z]+)")
_UNIT = {
    "b": 1,
    "kb": 1_000,
    "mb": 1_000**2,
    "gb": 1_000**3,
    "tb": 1_000**4,
    "kib": 1024,
    "mib": 1024**2,
    "gib": 1024**3,
    "tib": 1024**4,
}

ProbeFn = Callable[[str, float], tuple[int | None, float | None, str | None]]
RunFn = Callable[[list[str]], subprocess.CompletedProcess[str]]


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def hot_budgets() -> list[Any]:
    path = Path(__file__).with_name("perf_hot_endpoints.py")
    spec = importlib.util.spec_from_file_location("perf_hot_endpoints", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.budgets()


def probe_targets() -> list[dict[str, Any]]:
    api = os.getenv("PERF_BASE_URL", os.getenv("SMOKE_BASE_URL", "http://127.0.0.1:8000")).rstrip("/")
    keycloak = os.getenv(
        "SMOKE_KEYCLOAK_URL",
        f"http://127.0.0.1:{os.getenv('KEYCLOAK_PORT', '8080')}",
    ).rstrip("/")
    scorpio = os.getenv(
        "PERF_AUDIT_SCORPIO_URL",
        f"http://127.0.0.1:{os.getenv('SCORPIO_PORT', '9090')}",
    ).rstrip("/")
    dashboard = os.getenv(
        "PERF_AUDIT_DASHBOARD_URL",
        f"http://127.0.0.1:{os.getenv('DASHBOARD_PORT', '3000')}",
    ).rstrip("/")
    modeller = os.getenv(
        "PERF_AUDIT_MODELLER_URL",
        f"http://127.0.0.1:{os.getenv('DM_FRONTEND_PORT', '5001')}",
    ).rstrip("/")
    participate = os.getenv(
        "PERF_AUDIT_PARTICIPATE_URL",
        f"http://127.0.0.1:{os.getenv('PARTICIPATE_PORT', '5010')}",
    ).rstrip("/")
    vulens = os.getenv(
        "PERF_AUDIT_VULENS_URL",
        f"http://127.0.0.1:{os.getenv('VULENS_PORT', '5020')}",
    ).rstrip("/")

    targets: list[dict[str, Any]] = []
    for item in hot_budgets():
        targets.append(
            {"name": item.name, "url": f"{api}{item.path}", "budget_ms": item.budget_ms},
        )
    targets.extend(
        [
            {"name": "keycloak", "url": f"{keycloak}/realms/master", "budget_ms": None},
            {
                "name": "scorpio",
                "url": f"{scorpio}/ngsi-ld/v1/entities?type=AirQualityObserved&limit=1",
                "budget_ms": None,
            },
            {"name": "dashboard", "url": f"{dashboard}/", "budget_ms": None},
            {"name": "data_modeller", "url": modeller, "budget_ms": None},
            {"name": "participate", "url": participate, "budget_ms": None},
            {"name": "vulens", "url": f"{vulens}/v2/health/ready", "budget_ms": None},
        ]
    )
    return targets


def host_snapshot() -> dict[str, Any]:
    load_1, load_5, load_15 = os.getloadavg()
    info: dict[str, Any] = {
        "arch": platform.machine(),
        "load_average": {"1m": load_1, "5m": load_5, "15m": load_15},
    }
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        values: dict[str, int] = {}
        for line in meminfo.read_text(encoding="utf-8").splitlines():
            key, _, rest = line.partition(":")
            parts = rest.split()
            if key in {"MemTotal", "MemAvailable", "MemFree"} and parts:
                values[key] = int(parts[0]) * 1024
        info["memory_bytes"] = {
            "total": values.get("MemTotal"),
            "available": values.get("MemAvailable"),
        }
    return info


def parse_bytes(token: str) -> int | None:
    text = token.strip()
    if text in {"", "--"}:
        return None
    match = _BYTES.fullmatch(text)
    if match is None:
        return None
    scale = _UNIT.get(match.group(2).lower())
    if scale is None:
        return None
    return int(float(match.group(1)) * scale)


def parse_mem_usage(text: str) -> tuple[int | None, int | None]:
    left, separator, right = text.partition("/")
    if not separator:
        return parse_bytes(left), None
    return parse_bytes(left), parse_bytes(right)


def parse_cpu_percent(text: str) -> float | None:
    token = text.strip().rstrip("%").strip()
    if token in {"", "--"}:
        return None
    return float(token)


def parse_stats_object(obj: dict[str, Any]) -> dict[str, Any]:
    name = str(obj.get("Name") or obj.get("Container") or "").lstrip("/")
    mem_used, mem_limit = parse_mem_usage(str(obj.get("MemUsage") or ""))
    pids_text = str(obj.get("PIDs") or "")
    return {
        "name": name,
        "cpu_percent": parse_cpu_percent(str(obj.get("CPUPerc") or "")),
        "mem_bytes": mem_used,
        "mem_limit_bytes": mem_limit,
        "pids": int(pids_text) if pids_text.isdigit() else None,
    }


def parse_stats_stream(stdout: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in stdout.splitlines():
        text = line.strip()
        if not text:
            continue
        payload = json.loads(text)
        objects = payload if isinstance(payload, list) else [payload]
        for obj in objects:
            if isinstance(obj, dict):
                rows.append(parse_stats_object(obj))
    return [row for row in rows if row["name"].startswith("geotwin-")]


def is_emulated(host_arch: str, container_platform: str) -> bool:
    host = host_arch.lower()
    plat = container_platform.lower()
    arm_host = host in {"arm64", "aarch64"}
    amd64 = "amd64" in plat or "x86_64" in plat
    return arm_host and amd64


def _image_platform(image: dict[str, Any]) -> str:
    os_name = str(image.get("Os") or "")
    arch = str(image.get("Architecture") or "")
    if not os_name or not arch:
        return ""
    variant = str(image.get("Variant") or "")
    platform_name = f"{os_name}/{arch}"
    if variant:
        platform_name = f"{platform_name}/{variant}"
    return platform_name


def _declared_platform(value: str) -> str:
    """Keep a container Platform only when it names an architecture."""
    text = value.strip()
    if "/" not in text:
        return ""
    arch = text.split("/")[-1]
    if arch in {"", "linux"}:
        return ""
    return text


def platforms_from_inspect(
    payload: list[dict[str, Any]],
    images: list[dict[str, Any]] | None = None,
) -> dict[str, str]:
    by_id = {
        str(image.get("Id") or ""): _image_platform(image)
        for image in images or []
        if image.get("Id") and _image_platform(image)
    }
    platforms: dict[str, str] = {}
    for item in payload:
        name = str(item.get("Name") or "").lstrip("/")
        if not name:
            continue
        from_image = by_id.get(str(item.get("Image") or ""))
        declared = _declared_platform(str(item.get("Platform") or ""))
        platforms[name] = from_image or declared
    return platforms


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)


def aggregate_containers(
    sample_rows: list[list[dict[str, Any]]],
    platforms: dict[str, str],
    host_arch: str,
) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for sample in sample_rows:
        for row in sample:
            grouped.setdefault(str(row["name"]), []).append(row)

    containers: list[dict[str, Any]] = []
    for name in sorted(grouped):
        rows = grouped[name]
        cpus = [float(row["cpu_percent"]) for row in rows if row["cpu_percent"] is not None]
        mems = [float(row["mem_bytes"]) for row in rows if row["mem_bytes"] is not None]
        limit = next((row["mem_limit_bytes"] for row in rows if row["mem_limit_bytes"] is not None), None)
        container_platform = platforms.get(name) or ""
        cpu_mean = _mean(cpus)
        mem_mean = _mean(mems)
        containers.append(
            {
                "name": name,
                "platform": container_platform or None,
                "emulated": is_emulated(host_arch, container_platform),
                "samples": rows,
                "cpu_percent_mean": None if cpu_mean is None else round(cpu_mean, 2),
                "mem_bytes_mean": None if mem_mean is None else int(mem_mean),
                "mem_limit_bytes": limit,
            }
        )
    return containers


def run_probes(targets: list[dict[str, Any]], probe: ProbeFn, *, timeout_s: float) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for target in targets:
        status, elapsed, error = probe(str(target["url"]), timeout_s)
        budget = target.get("budget_ms")
        over = bool(budget is not None and elapsed is not None and elapsed > float(budget))
        row: dict[str, Any] = {
            "name": target["name"],
            "url": target["url"],
            "status": status,
            "ms": None if elapsed is None else round(elapsed, 1),
            "ok": status is not None and status < 500,
            "down": status is None,
            "budget_ms": budget,
            "over_budget": over,
        }
        if error:
            row["error"] = error
        rows.append(row)
    return rows


def request_stats(
    name: str,
    url: str,
    samples: list[float],
    errors: int,
    budget_ms: float | None,
) -> dict[str, Any]:
    median = statistics.median(samples) if samples else None
    return {
        "name": name,
        "url": url,
        "count": len(samples),
        "median_ms": None if median is None else round(float(median), 1),
        "max_ms": None if not samples else round(max(samples), 1),
        "errors": errors,
        "budget_ms": budget_ms,
        "over_budget": bool(budget_ms is not None and median is not None and median > float(budget_ms)),
    }


def load_enabled() -> bool:
    return os.getenv("PERF_AUDIT_LOAD", "1").lower() not in {"0", "false", "no"}


def load_concurrency() -> int:
    return max(1, int(os.getenv("PERF_AUDIT_LOAD_CONCURRENCY", "4")))


def assemble_report(
    *,
    host: dict[str, Any],
    stats_samples: list[str],
    inspect_payload: list[dict[str, Any]] | None,
    probes: list[dict[str, Any]],
    interval_s: float,
    docker_error: str | None,
    generated_at: str,
    images: list[dict[str, Any]] | None = None,
    load: dict[str, Any] | None = None,
) -> dict[str, Any]:
    parsed = [parse_stats_stream(blob) for blob in stats_samples]
    platforms = platforms_from_inspect(inspect_payload or [], images)
    return {
        "generated_at": generated_at,
        "host": host,
        "docker": {
            "available": bool(stats_samples),
            "error": docker_error,
            "samples": len(stats_samples),
            "interval_s": interval_s,
            "containers": aggregate_containers(parsed, platforms, str(host.get("arch") or "")),
        },
        "probes": probes,
        "load": load
        or {
            "concurrency": None,
            "skipped": "not run",
            "samples": 0,
            "error": None,
            "containers": [],
            "requests": [],
        },
    }


def format_bytes(size: int | None) -> str:
    if size is None:
        return "n/a"
    value = float(size)
    unit = "B"
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024 or unit == "GiB":
            break
        value /= 1024
    return f"{value:.1f} {unit}"


def render_markdown(report: dict[str, Any]) -> str:
    host = report["host"]
    load = host.get("load_average") or {}
    memory = host.get("memory_bytes") or {}
    containers = report["docker"]["containers"]
    lines = [
        "# GeoTwin performance audit",
        "",
        f"Generated: {report['generated_at']}",
        "",
        "## Host",
        "",
        f"- arch: {host.get('arch') or 'unknown'}",
        (
            f"- load average: {load.get('1m', 'n/a')} {load.get('5m', 'n/a')} "
            f"{load.get('15m', 'n/a')}"
        ),
    ]
    if memory:
        lines.append(
            "- memory available: "
            f"{format_bytes(memory.get('available'))} / {format_bytes(memory.get('total'))}"
        )
    docker = report["docker"]
    lines.extend(["", "## Containers", ""])
    if docker.get("error"):
        lines.append(f"Docker: {docker['error']}")
        lines.append("")
    if not containers:
        lines.append("No geotwin-* containers in the sample.")
        lines.append("")
    else:
        lines.append("| container | cpu mean | memory mean | platform | emulated |")
        lines.append("| --- | --- | --- | --- | --- |")
        for container in containers:
            cpu = container["cpu_percent_mean"]
            lines.append(
                "| {name} | {cpu} | {mem} | {platform} | {emulated} |".format(
                    name=container["name"],
                    cpu="n/a" if cpu is None else f"{cpu:.2f}%",
                    mem=format_bytes(container["mem_bytes_mean"]),
                    platform=container["platform"] or "unknown",
                    emulated="yes" if container["emulated"] else "no",
                )
            )
        lines.append("")
        by_cpu = [item for item in containers if item["cpu_percent_mean"] is not None]
        by_mem = [item for item in containers if item["mem_bytes_mean"] is not None]
        if by_cpu:
            hottest = max(by_cpu, key=lambda item: item["cpu_percent_mean"])
            lines.append(
                f"Highest CPU: {hottest['name']} ({hottest['cpu_percent_mean']:.2f}%)."
            )
        if by_mem:
            largest = max(by_mem, key=lambda item: item["mem_bytes_mean"])
            lines.append(
                f"Highest memory: {largest['name']} ({format_bytes(largest['mem_bytes_mean'])})."
            )
        lines.append("")

    emulated = [item["name"] for item in containers if item["emulated"]]
    lines.extend(["## Emulated", ""])
    if emulated:
        for name in emulated:
            match = next(item for item in containers if item["name"] == name)
            lines.append(f"- {name} ({match['platform']}) on {host.get('arch')}")
    else:
        lines.append("None.")
    lines.append("")

    lines.extend(["## Probes", ""])
    lines.append("| name | status | ms | budget ms | note |")
    lines.append("| --- | --- | --- | --- | --- |")
    attention: list[str] = []
    for probe in report["probes"]:
        if probe.get("down"):
            note = "down"
            attention.append(f"{probe['name']} is down")
        elif probe.get("over_budget"):
            note = "over budget"
            attention.append(
                f"{probe['name']} is over budget ({probe['ms']} ms > {probe['budget_ms']} ms)"
            )
        elif probe.get("ok"):
            note = "ok"
        else:
            note = f"HTTP {probe.get('status')}"
            attention.append(f"{probe['name']} returned HTTP {probe.get('status')}")
        lines.append(
            "| {name} | {status} | {ms} | {budget} | {note} |".format(
                name=probe["name"],
                status="down" if probe.get("down") else probe.get("status"),
                ms="n/a" if probe.get("ms") is None else probe["ms"],
                budget="n/a" if probe.get("budget_ms") is None else probe["budget_ms"],
                note=note,
            )
        )
    lines.extend(["", "## Under read load", ""])
    load = report.get("load") or {}
    if load.get("skipped"):
        lines.append(f"Load phase skipped: {load['skipped']}.")
        lines.append("")
    else:
        lines.append(
            f"Concurrency {load.get('concurrency')} across the services that answered the idle probe."
        )
        if load.get("error"):
            lines.append(f"Docker during load: {load['error']}")
        load_containers = load.get("containers") or []
        if not load_containers:
            lines.append("No container samples during load.")
            lines.append("")
        else:
            idle_cpu = {
                item["name"]: item["cpu_percent_mean"]
                for item in containers
                if item["cpu_percent_mean"] is not None
            }
            lines.append("| container | cpu mean | change from idle | memory mean |")
            lines.append("| --- | --- | --- | --- |")
            for container in load_containers:
                cpu = container["cpu_percent_mean"]
                previous = idle_cpu.get(container["name"])
                if cpu is None or previous is None:
                    change = "n/a"
                else:
                    change = f"{cpu - previous:+.2f} pp"
                lines.append(
                    "| {name} | {cpu} | {change} | {mem} |".format(
                        name=container["name"],
                        cpu="n/a" if cpu is None else f"{cpu:.2f}%",
                        change=change,
                        mem=format_bytes(container["mem_bytes_mean"]),
                    )
                )
            lines.append("")
        lines.append("| probe | idle ms | load median | load max | requests | errors | note |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        idle_ms = {item["name"]: item.get("ms") for item in report["probes"]}
        for row in load.get("requests") or []:
            if row.get("errors"):
                note = "errors"
                noun = "request" if row["errors"] == 1 else "requests"
                attention.append(f"{row['name']} had {row['errors']} failed {noun} under load")
            elif row.get("over_budget"):
                note = "over budget"
                attention.append(
                    f"{row['name']} load median is over budget "
                    f"({row['median_ms']} ms > {row['budget_ms']} ms)"
                )
            else:
                note = "ok"
            lines.append(
                "| {name} | {idle} | {median} | {max_ms} | {count} | {errors} | {note} |".format(
                    name=row["name"],
                    idle="n/a" if idle_ms.get(row["name"]) is None else idle_ms[row["name"]],
                    median="n/a" if row.get("median_ms") is None else row["median_ms"],
                    max_ms="n/a" if row.get("max_ms") is None else row["max_ms"],
                    count=row.get("count", 0),
                    errors=row.get("errors", 0),
                    note=note,
                )
            )
        lines.append("")

    lines.extend(["## Needs a look", ""])
    if attention or emulated:
        for name in emulated:
            lines.append(f"- {name} is emulated")
        for item in attention:
            lines.append(f"- {item}")
    else:
        lines.append("Nothing flagged.")
    lines.append("")
    return "\n".join(lines)


def timed_get(url: str, timeout_s: float) -> tuple[int | None, float | None, str | None]:
    request = urllib.request.Request(
        url,
        method="GET",
        headers={"Accept": "application/ld+json, application/json;q=0.9, */*;q=0.8"},
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            response.read()
            return response.status, (time.perf_counter() - started) * 1000, None
    except urllib.error.HTTPError as exc:
        exc.read(4096)
        return exc.code, (time.perf_counter() - started) * 1000, None
    except Exception as exc:
        return None, None, str(exc)


def _run(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, check=False, capture_output=True, text=True)


def _docker_samples(
    samples: int,
    interval_s: float,
    run: RunFn,
    sleep: Callable[[float], None],
) -> tuple[list[str], str | None]:
    blobs: list[str] = []
    error: str | None = None
    try:
        for index in range(samples):
            if index:
                sleep(interval_s)
            completed = run(["docker", "stats", "--no-stream", "--format", "{{json .}}"])
            if completed.returncode != 0:
                error = (completed.stderr or completed.stdout or "docker stats failed").strip()
                break
            blobs.append(completed.stdout)
    except OSError as exc:
        error = str(exc)
    return blobs, error


def _drive_load(
    probes: list[dict[str, Any]],
    *,
    samples: int,
    interval_s: float,
    concurrency: int,
    run: RunFn,
    sleep: Callable[[float], None],
    probe: ProbeFn,
    platforms: dict[str, str],
    host_arch: str,
) -> dict[str, Any]:
    reachable = [item for item in probes if item.get("ok")]
    if not reachable:
        return {
            "concurrency": concurrency,
            "skipped": "no reachable probes",
            "samples": 0,
            "error": None,
            "containers": [],
            "requests": [],
        }

    stop = threading.Event()
    latencies: dict[str, list[float]] = {str(item["url"]): [] for item in reachable}
    errors = {str(item["url"]): 0 for item in reachable}
    lock = threading.Lock()

    def worker() -> None:
        while not stop.is_set():
            for item in reachable:
                if stop.is_set():
                    return
                status, elapsed, _error = probe(str(item["url"]), PROBE_TIMEOUT_S)
                with lock:
                    if status is not None and status < 500 and elapsed is not None:
                        latencies[str(item["url"])].append(elapsed)
                    else:
                        errors[str(item["url"])] += 1

    threads = [
        threading.Thread(target=worker, name=f"perf-audit-load-{index}", daemon=True)
        for index in range(concurrency)
    ]
    for thread in threads:
        thread.start()
    blobs, error = _docker_samples(samples, interval_s, run, sleep)
    stop.set()
    for thread in threads:
        thread.join(timeout=PROBE_TIMEOUT_S + 1)

    parsed = [parse_stats_stream(blob) for blob in blobs]
    return {
        "concurrency": concurrency,
        "skipped": None,
        "samples": len(blobs),
        "error": error,
        "containers": aggregate_containers(parsed, platforms, host_arch),
        "requests": [
            request_stats(
                str(item["name"]),
                str(item["url"]),
                latencies[str(item["url"])],
                errors[str(item["url"])],
                item.get("budget_ms"),
            )
            for item in reachable
        ],
    }


def collect(
    *,
    samples: int,
    interval_s: float,
    run: RunFn = _run,
    sleep: Callable[[float], None] = time.sleep,
    probe: ProbeFn = timed_get,
    host: dict[str, Any] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    host_info = host if host is not None else host_snapshot()
    blobs, docker_error = _docker_samples(samples, interval_s, run, sleep)

    inspect_payload: list[dict[str, Any]] = []
    if blobs:
        names = sorted({row["name"] for blob in blobs for row in parse_stats_stream(blob)})
        if names:
            try:
                inspected = run(["docker", "inspect", *names])
            except OSError as exc:
                inspected = None
                if docker_error is None:
                    docker_error = str(exc)
            if inspected is not None and inspected.returncode == 0:
                parsed = json.loads(inspected.stdout)
                if isinstance(parsed, list):
                    inspect_payload = [item for item in parsed if isinstance(item, dict)]
            elif inspected is not None and docker_error is None:
                docker_error = (inspected.stderr or "docker inspect failed").strip()

    image_payload: list[dict[str, Any]] = []
    image_ids = sorted({str(item.get("Image") or "") for item in inspect_payload if item.get("Image")})
    if image_ids:
        try:
            images = run(["docker", "image", "inspect", *image_ids])
        except OSError as exc:
            images = None
            if docker_error is None:
                docker_error = str(exc)
        if images is not None and images.returncode == 0:
            parsed_images = json.loads(images.stdout)
            if isinstance(parsed_images, list):
                image_payload = [item for item in parsed_images if isinstance(item, dict)]
        elif images is not None and docker_error is None:
            docker_error = (images.stderr or "docker image inspect failed").strip()

    probes = run_probes(probe_targets(), probe, timeout_s=PROBE_TIMEOUT_S)
    platforms = platforms_from_inspect(inspect_payload, image_payload)
    if load_enabled():
        load = _drive_load(
            probes,
            samples=samples,
            interval_s=interval_s,
            concurrency=load_concurrency(),
            run=run,
            sleep=sleep,
            probe=probe,
            platforms=platforms,
            host_arch=str(host_info.get("arch") or ""),
        )
    else:
        load = {
            "concurrency": None,
            "skipped": "disabled",
            "samples": 0,
            "error": None,
            "containers": [],
            "requests": [],
        }
    stamp = generated_at or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    if not blobs and docker_error is None:
        docker_error = "docker stats produced no sample"
    return assemble_report(
        host=host_info,
        stats_samples=blobs,
        inspect_payload=inspect_payload,
        images=image_payload,
        probes=probes,
        interval_s=interval_s,
        docker_error=docker_error,
        generated_at=stamp,
        load=load,
    )


def write_report(report: dict[str, Any], directory: Path, stamp: str) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    json_path = directory / f"audit-{stamp}.json"
    md_path = directory / f"audit-{stamp}.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, md_path


def main() -> int:
    samples = int(os.getenv("PERF_AUDIT_SAMPLES", "3"))
    interval_s = float(os.getenv("PERF_AUDIT_INTERVAL_S", "5"))
    if samples < 1:
        print("PERF_AUDIT_SAMPLES must be >= 1", file=sys.stderr)
        return 1
    report = collect(samples=samples, interval_s=interval_s)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    directory = Path(os.getenv("PERF_AUDIT_DIR", str(repo_root() / ".geotwin" / "perf")))
    json_path, md_path = write_report(report, directory, stamp)
    print(json_path)
    print(md_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
