"""Tests for backup inventory and path validation."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from backup.service import (
    list_backups,
    resolve_backup_id,
    validate_restore_request,
)


def test_resolve_backup_id_rejects_traversal(tmp_path: Path) -> None:
    root = tmp_path / "backups"
    root.mkdir()
    with patch("backup.service.backups_dir", return_value=root):
        with pytest.raises(ValueError, match="Invalid"):
            resolve_backup_id("../etc/passwd")


def test_list_backups_sorted_newest_first(tmp_path: Path) -> None:
    root = tmp_path / "backups"
    geotwin = root / "geotwin"
    geotwin.mkdir(parents=True)
    older = geotwin / "geotwin-20240101-120000.dump"
    newer = geotwin / "geotwin-20240201-120000.dump"
    older.write_bytes(b"x" * 10)
    newer.write_bytes(b"y" * 20)
    old_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC).timestamp()
    new_time = datetime(2024, 2, 1, 12, 0, 0, tzinfo=UTC).timestamp()
    import os

    os.utime(older, (old_time, old_time))
    os.utime(newer, (new_time, new_time))

    with patch("backup.service.backups_dir", return_value=root):
        items = list_backups()
    assert len(items) == 2
    assert items[0].id == "geotwin/geotwin-20240201-120000.dump"
    assert items[0].size_bytes == 20
    assert items[1].size_bytes == 10


def test_validate_restore_service_mismatch(tmp_path: Path) -> None:
    root = tmp_path / "backups"
    garage_dir = root / "garage"
    garage_dir.mkdir(parents=True)
    archive = garage_dir / "garage-volumes-2024.tar.gz"
    archive.write_bytes(b"fake")

    with patch("backup.service.backups_dir", return_value=root):
        with pytest.raises(ValueError, match="not valid"):
            validate_restore_request("garage/garage-volumes-2024.tar.gz", "postgres")


def test_validate_restore_ok(tmp_path: Path) -> None:
    root = tmp_path / "backups"
    geotwin = root / "geotwin"
    geotwin.mkdir(parents=True)
    dump = geotwin / "geotwin-2024.dump"
    dump.write_bytes(b"fake")

    with patch("backup.service.backups_dir", return_value=root):
        path = validate_restore_request("geotwin/geotwin-2024.dump", "postgres")
    assert path.name == "geotwin-2024.dump"