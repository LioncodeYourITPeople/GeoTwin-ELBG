"""Tests for catalog-aware retention job."""

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "storage"))
sys.path.insert(0, str(ROOT / "rest"))


def test_retention_dry_run_returns_catalog_policies():
    from app.jobs.retention import run_retention

    result = asyncio.run(run_retention(dry_run=True))
    assert result["dry_run"] is True
    assert "catalog_retention_policies" in result
    assert isinstance(result["catalog_retention_policies"], list)
    assert "actions" in result
