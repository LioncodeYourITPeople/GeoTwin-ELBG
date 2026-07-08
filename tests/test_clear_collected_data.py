"""Tests for collected-data cleanup script."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


def _load_clear_script():
    path = Path(__file__).resolve().parents[1] / "scripts" / "clear_collected_data.py"
    spec = importlib.util.spec_from_file_location("clear_collected_data", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_collected_data_tables_include_core_ingestion_tables() -> None:
    module = _load_clear_script()
    tables = set(module.COLLECTED_DATA_TABLES)
    assert "ngsi_observation_history" in tables
    assert "reference_osm_roads" in tables
    assert "environmental_raster_layers" in tables
    assert "proposals" not in tables


def test_main_requires_confirm_without_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    module = _load_clear_script()

    async def _fake_counts(_session):
        return dict.fromkeys(module.COLLECTED_DATA_TABLES, 0)

    monkeypatch.setattr(module, "_table_counts", _fake_counts)
    monkeypatch.setattr(module, "_clear_local_artifacts", lambda *, dry_run: [])

    assert module.main([]) == 1


def test_main_dry_run_succeeds_without_confirm(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    module = _load_clear_script()

    async def _fake_counts(_session):
        counts = dict.fromkeys(module.COLLECTED_DATA_TABLES, 0)
        counts["ngsi_observation_history"] = 3
        counts["reference_osm_roads"] = 1
        return counts

    monkeypatch.setattr(module, "_table_counts", _fake_counts)
    monkeypatch.setattr(module, "_clear_local_artifacts", lambda *, dry_run: [])

    assert module.main(["--dry-run"]) == 0
    output = capsys.readouterr().out
    assert "Dry run" in output
    assert "ngsi_observation_history: 3" in output
