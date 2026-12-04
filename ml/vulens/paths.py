"""Saved VuLens cluster artifact."""

from __future__ import annotations

from pathlib import Path

from geotwin_paths import processed_dir


def clusters_path() -> Path:
    return processed_dir() / "vulens" / "clusters.geojson"
