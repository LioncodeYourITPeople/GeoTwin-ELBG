"""GeoTwin jobs CLI bootstrap."""

from __future__ import annotations

import os

from geotwin_paths import repo_root


def test_jobs_cli_bootstrap_sets_geotwin_root(monkeypatch) -> None:
    monkeypatch.delenv("GEOTWIN_ROOT", raising=False)
    from jobs.__main__ import _bootstrap

    _bootstrap()
    assert os.environ["GEOTWIN_ROOT"] == str(repo_root())


def test_worker_status_uses_geotwin_root_when_set(monkeypatch, tmp_path) -> None:
    twin_root = tmp_path / "twin"
    twin_root.mkdir()
    monkeypatch.setenv("GEOTWIN_ROOT", str(twin_root))
    monkeypatch.delenv("JOBS_STATE_DIR", raising=False)
    from vendor.jobs.daemon import worker_status

    status = worker_status()
    assert status["log_file"] == str(twin_root / ".geotwin" / "jobs.log")
    assert status["state_dir"] == str(twin_root / ".geotwin")