"""GeoTwin jobs CLI bootstrap."""

from __future__ import annotations

import os

from geotwin_paths import apply_vendor_env, relative_path, repo_root


def test_jobs_cli_bootstrap_sets_geotwin_root(monkeypatch) -> None:
    monkeypatch.delenv("GEOTWIN_ROOT", raising=False)
    monkeypatch.delenv("REPO_ROOT", raising=False)
    from jobs.__main__ import _bootstrap

    _bootstrap()
    assert os.environ["GEOTWIN_ROOT"] == str(repo_root())
    assert os.environ["JOBS_STATE_SUBDIR"] == ".geotwin"


def test_worker_status_uses_geotwin_root_when_set(monkeypatch, tmp_path) -> None:
    twin_root = tmp_path / "twin"
    twin_root.mkdir()
    monkeypatch.chdir(twin_root)
    monkeypatch.delenv("JOBS_STATE_DIR", raising=False)
    apply_vendor_env()
    monkeypatch.setenv("JOBS_REPO_ROOT", str(twin_root))
    monkeypatch.setenv("REPO_ROOT", str(twin_root))

    from vendor.jobs.daemon import worker_status as raw_worker_status

    raw = raw_worker_status()
    assert relative_path(raw["log_file"]) == ".geotwin/jobs.log"
    assert relative_path(raw["state_dir"]) == ".geotwin"