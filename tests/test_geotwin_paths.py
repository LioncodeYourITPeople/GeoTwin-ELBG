from __future__ import annotations

from pathlib import Path

from geotwin_paths import relative_path, relativize_paths, repo_root


def test_relative_path_from_repo_root() -> None:
    root = repo_root()
    absolute = root / ".geotwin" / "data" / "processed" / "training" / "dataset_manifest.json"
    assert (
        relative_path(absolute)
        == ".geotwin/data/processed/training/dataset_manifest.json"
    )


def test_relativize_paths_rewrites_nested_config_paths() -> None:
    root = repo_root()
    absolute = str(root / ".geotwin" / "data" / "processed" / "models" / "lstm")
    payload = {
        "config": {"output_dir": absolute},
        "dataset_dir": absolute,
        "note": "keep me",
    }
    rewritten = relativize_paths(payload)
    expected = ".geotwin/data/processed/models/lstm"
    assert rewritten["config"]["output_dir"] == expected
    assert rewritten["dataset_dir"] == expected
    assert rewritten["note"] == "keep me"


def test_relative_path_falls_back_to_state_dir_marker() -> None:
    outside = Path("/tmp/.geotwin/data/processed/training/dataset_manifest.json")
    assert relative_path(outside) == ".geotwin/data/processed/training/dataset_manifest.json"
