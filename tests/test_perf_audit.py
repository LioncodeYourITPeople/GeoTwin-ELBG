"""Report builder for the system performance audit. No live Docker."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path


def _audit():
    path = Path(__file__).resolve().parents[1] / "scripts" / "perf_audit.py"
    spec = importlib.util.spec_from_file_location("perf_audit", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _stats_line(name: str, cpu: str, mem: str) -> str:
    return json.dumps(
        {"Name": name, "CPUPerc": cpu, "MemUsage": mem, "PIDs": "2"},
    )


def test_probe_targets_include_hot_paths_and_sidecars() -> None:
    audit = _audit()
    names = [item["name"] for item in audit.probe_targets()]
    assert names[:5] == [
        "health",
        "catalog_datasets",
        "map_layers",
        "ldes_index",
        "catalog_jsonld",
    ]
    assert "keycloak" in names
    assert "scorpio" in names
    assert "dashboard" in names
    assert "vulens" in names
    health = next(item for item in audit.probe_targets() if item["name"] == "health")
    assert health["budget_ms"] == 800
    vulens = next(item for item in audit.probe_targets() if item["name"] == "vulens")
    assert vulens["url"].endswith("/v2/health/ready")
    assert vulens["budget_ms"] is None


def test_report_mean_cpu_and_emulation() -> None:
    audit = _audit()

    def fake_probe(url: str, timeout_s: float) -> tuple[int | None, float | None, str | None]:
        assert timeout_s == audit.PROBE_TIMEOUT_S
        if url.endswith("/health"):
            return 200, 10.0, None
        return None, None, "connection refused"

    targets = [
        {"name": "health", "url": "http://127.0.0.1:8000/health", "budget_ms": 800},
        {"name": "vulens", "url": "http://127.0.0.1:5020/v2/health/ready", "budget_ms": None},
    ]
    probes = audit.run_probes(targets, fake_probe, timeout_s=audit.PROBE_TIMEOUT_S)
    sample_a = "\n".join(
        [
            _stats_line("geotwin-vulens", "10.0%", "100MiB / 1GiB"),
            _stats_line("geotwin-api", "1.0%", "40MiB / 1GiB"),
            _stats_line("other-web", "90.0%", "1GiB / 2GiB"),
        ]
    )
    sample_b = "\n".join(
        [
            _stats_line("geotwin-vulens", "30.0%", "300MiB / 1GiB"),
            _stats_line("geotwin-api", "3.0%", "60MiB / 1GiB"),
        ]
    )
    report = audit.assemble_report(
        host={"arch": "arm64", "load_average": {"1m": 0.2, "5m": 0.2, "15m": 0.1}},
        stats_samples=[sample_a, sample_b],
        inspect_payload=[
            {"Name": "/geotwin-vulens", "Platform": "linux/amd64"},
            {"Name": "/geotwin-api", "Platform": "linux/arm64"},
        ],
        probes=probes,
        interval_s=5,
        docker_error=None,
        generated_at="2026-12-04T10:00:00Z",
    )

    assert set(report) == {"generated_at", "host", "docker", "probes", "load"}
    containers = {item["name"]: item for item in report["docker"]["containers"]}
    assert set(containers) == {"geotwin-api", "geotwin-vulens"}
    assert containers["geotwin-vulens"]["cpu_percent_mean"] == 20.0
    assert containers["geotwin-vulens"]["emulated"] is True
    assert containers["geotwin-vulens"]["platform"] == "linux/amd64"
    assert containers["geotwin-api"]["emulated"] is False

    image_report = audit.assemble_report(
        host={"arch": "aarch64", "load_average": {"1m": 0, "5m": 0, "15m": 0}},
        stats_samples=[_stats_line("geotwin-vulens", "4.0%", "10MiB / 1GiB")],
        inspect_payload=[
            {"Name": "/geotwin-vulens", "Platform": "linux", "Image": "sha256:abc"},
        ],
        images=[{"Id": "sha256:abc", "Os": "linux", "Architecture": "amd64"}],
        probes=[],
        interval_s=5,
        docker_error=None,
        generated_at="2026-12-04T10:00:00Z",
    )
    flagged = image_report["docker"]["containers"][0]
    assert flagged["platform"] == "linux/amd64"
    assert flagged["emulated"] is True
    assert report["docker"]["available"] is True
    assert report["docker"]["samples"] == 2

    health = next(item for item in report["probes"] if item["name"] == "health")
    vulens = next(item for item in report["probes"] if item["name"] == "vulens")
    assert health["ok"] is True
    assert health["over_budget"] is False
    assert vulens["down"] is True

    markdown = audit.render_markdown(report)
    assert "Highest CPU: geotwin-vulens (20.00%)" in markdown
    assert "geotwin-vulens (linux/amd64) on arm64" in markdown
    assert "vulens is down" in markdown


def test_docker_outage_still_keeps_probes() -> None:
    audit = _audit()
    report = audit.assemble_report(
        host={"arch": "x86_64", "load_average": {"1m": 1, "5m": 1, "15m": 1}},
        stats_samples=[],
        inspect_payload=[],
        probes=[
            {
                "name": "health",
                "url": "http://127.0.0.1:8000/health",
                "status": None,
                "ms": None,
                "ok": False,
                "down": True,
                "budget_ms": 800,
                "over_budget": False,
                "error": "connection refused",
            }
        ],
        interval_s=5,
        docker_error="Cannot connect to the Docker daemon",
        generated_at="2026-12-04T10:00:00Z",
    )
    assert report["docker"]["available"] is False
    assert report["docker"]["containers"] == []
    assert report["probes"][0]["down"] is True
    assert "Cannot connect to the Docker daemon" in audit.render_markdown(report)


def test_load_phase_shows_cpu_and_latency_change() -> None:
    audit = _audit()
    idle = "\n".join(
        [
            _stats_line("geotwin-api", "2.0%", "40MiB / 1GiB"),
            _stats_line("geotwin-keycloak", "1.0%", "500MiB / 2GiB"),
        ]
    )
    probes = [
        {
            "name": "health",
            "url": "http://127.0.0.1:8000/health",
            "status": 200,
            "ms": 12.0,
            "ok": True,
            "down": False,
            "budget_ms": 800,
            "over_budget": False,
        },
        {
            "name": "vulens",
            "url": "http://127.0.0.1:5020/v2/health/ready",
            "status": None,
            "ms": None,
            "ok": False,
            "down": True,
            "budget_ms": None,
            "over_budget": False,
        },
    ]
    report = audit.assemble_report(
        host={"arch": "arm64", "load_average": {"1m": 0.4, "5m": 0.3, "15m": 0.2}},
        stats_samples=[idle],
        inspect_payload=[{"Name": "/geotwin-api", "Platform": "linux/arm64"}],
        probes=probes,
        interval_s=5,
        docker_error=None,
        generated_at="2026-12-04T10:00:00Z",
        load={
            "concurrency": 4,
            "skipped": None,
            "samples": 1,
            "error": None,
            "containers": [
                {
                    "name": "geotwin-api",
                    "platform": "linux/arm64",
                    "emulated": False,
                    "samples": [],
                    "cpu_percent_mean": 40.0,
                    "mem_bytes_mean": 50 * 1024 * 1024,
                    "mem_limit_bytes": 1024**3,
                }
            ],
            "requests": [
                audit.request_stats(
                    "health",
                    "http://127.0.0.1:8000/health",
                    [10.0, 20.0, 30.0],
                    1,
                    800,
                )
            ],
        },
    )
    health = report["load"]["requests"][0]
    assert health["count"] == 3
    assert health["median_ms"] == 20.0
    assert health["max_ms"] == 30.0
    assert health["errors"] == 1
    markdown = audit.render_markdown(report)
    assert "Under read load" in markdown
    assert "geotwin-api" in markdown
    assert "+38.00 pp" in markdown
    assert "health had 1 failed request under load" in markdown
