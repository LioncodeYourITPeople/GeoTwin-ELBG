"""Tests for collected-data cleanup script and module."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from db.collected_data_clear import COLLECTED_DATA_TABLES, CollectedDataPreview


def _load_clear_script():
    path = Path(__file__).resolve().parents[1] / "scripts" / "clear_collected_data.py"
    spec = importlib.util.spec_from_file_location("clear_collected_data_cli", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_collected_data_tables_include_core_ingestion_tables() -> None:
    tables = set(COLLECTED_DATA_TABLES)
    assert "ngsi_observation_history" in tables
    assert "reference_osm_roads" in tables
    assert "environmental_raster_layers" in tables
    assert "proposals" not in tables


def test_main_requires_confirm_without_dry_run(monkeypatch: pytest.MonkeyPatch) -> None:
    from db import collected_data_clear

    module = _load_clear_script()

    async def _fake_preview() -> CollectedDataPreview:
        counts = dict.fromkeys(COLLECTED_DATA_TABLES, 0)
        return CollectedDataPreview(
            table_counts=counts,
            total_rows=0,
            local_artifact_actions=[],
        )

    monkeypatch.setattr(collected_data_clear, "preview_collected_data", _fake_preview)

    assert module.main([]) == 1


def test_main_dry_run_succeeds_without_confirm(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from db import collected_data_clear

    module = _load_clear_script()

    async def _fake_preview() -> CollectedDataPreview:
        counts = dict.fromkeys(COLLECTED_DATA_TABLES, 0)
        counts["ngsi_observation_history"] = 3
        counts["reference_osm_roads"] = 1
        return CollectedDataPreview(
            table_counts=counts,
            total_rows=4,
            local_artifact_actions=[],
        )

    monkeypatch.setattr(collected_data_clear, "preview_collected_data", _fake_preview)

    assert module.main(["--dry-run"]) == 0
    output = capsys.readouterr().out
    assert "Dry run" in output
    assert "ngsi_observation_history: 3" in output