from __future__ import annotations

from geotwin_paths import relative_path


def test_display_state_path_strips_repo_prefix() -> None:
    path = "/Users/dev/work/GeoTwin-ELBG/.geotwin/jobs.log"
    assert relative_path(path) == ".geotwin/jobs.log"


def test_display_state_path_fallback_basename() -> None:
    assert relative_path("/var/log/jobs.log") == "jobs.log"