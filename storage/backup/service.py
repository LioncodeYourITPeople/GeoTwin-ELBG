"""List, validate, and run local backup/restore shell scripts."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable, Literal

from geotwin_paths import backups_dir, repo_root

BackupKind = Literal["geotwin", "scorpio", "garage"]
BackupTarget = Literal["geotwin", "scorpio", "garage", "all"]
RestoreService = Literal["postgres", "scorpio-db", "garage"]

KIND_DIRS: tuple[BackupKind, ...] = ("geotwin", "scorpio", "garage")

RESTORE_PHRASES: dict[RestoreService, str] = {
    "postgres": "RESTORE GEOTWIN DB",
    "scorpio-db": "RESTORE SCORPIO DB",
    "garage": "RESTORE GARAGE",
}

_SERVICE_KIND: dict[RestoreService, BackupKind] = {
    "postgres": "geotwin",
    "scorpio-db": "scorpio",
    "garage": "garage",
}

_BACKUP_EXTENSIONS: dict[BackupKind, tuple[str, ...]] = {
    "geotwin": (".dump",),
    "scorpio": (".dump",),
    "garage": (".tar.gz",),
}


@dataclass(frozen=True, slots=True)
class BackupFile:
    id: str
    kind: BackupKind
    size_bytes: int
    modified_at: datetime


@dataclass(frozen=True, slots=True)
class BackupRunResult:
    ok: bool
    target: BackupTarget
    created: list[str]
    output: str


@dataclass(frozen=True, slots=True)
class RestoreRunResult:
    ok: bool
    backup_id: str
    service: RestoreService
    output: str


def _scripts_dir() -> Path:
    return repo_root() / "storage" / "backup"


def _run_script(script: str, *args: str) -> str:
    path = _scripts_dir() / script
    if not path.is_file():
        raise FileNotFoundError(f"Backup script not found: {path}")
    completed = subprocess.run(
        [str(path), *args],
        cwd=repo_root(),
        capture_output=True,
        text=True,
        check=False,
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    if completed.returncode != 0:
        tail = output.strip() or f"exit code {completed.returncode}"
        raise RuntimeError(f"{script} failed: {tail}")
    return output.strip()


def _backup_id_for_path(path: Path) -> str:
    root = backups_dir().resolve()
    resolved = path.resolve()
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError as exc:
        raise ValueError(f"Path is not under backups directory: {path}") from exc


def resolve_backup_id(backup_id: str) -> Path:
    """Resolve a backup id to an absolute path under ``.geotwin/backups/``."""
    normalized = backup_id.strip().replace("\\", "/").lstrip("/")
    if not normalized or ".." in normalized.split("/"):
        raise ValueError("Invalid backup id")
    root = backups_dir().resolve()
    candidate = (root / normalized).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("Invalid backup id") from exc
    if not candidate.is_file():
        raise ValueError(f"Backup file not found: {backup_id}")
    return candidate


def validate_restore_request(backup_id: str, service: RestoreService) -> Path:
    path = resolve_backup_id(backup_id)
    kind = _SERVICE_KIND[service]
    bid = _backup_id_for_path(path)
    if not bid.startswith(f"{kind}/"):
        raise ValueError(f"Backup {backup_id!r} is not valid for service {service!r}")
    allowed = _BACKUP_EXTENSIONS[kind]
    if not any(bid.endswith(ext) for ext in allowed):
        raise ValueError(f"Backup file type does not match service {service!r}")
    return path


def list_backups() -> list[BackupFile]:
    root = backups_dir()
    items: list[BackupFile] = []
    if not root.is_dir():
        return items
    for kind in KIND_DIRS:
        kind_dir = root / kind
        if not kind_dir.is_dir():
            continue
        for path in kind_dir.iterdir():
            if not path.is_file():
                continue
            suffixes = _BACKUP_EXTENSIONS[kind]
            if not any(path.name.endswith(ext) for ext in suffixes):
                continue
            stat = path.stat()
            items.append(
                BackupFile(
                    id=_backup_id_for_path(path),
                    kind=kind,
                    size_bytes=stat.st_size,
                    modified_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC),
                )
            )
    items.sort(key=lambda item: item.modified_at, reverse=True)
    return items


def _newest_backup_id(kind: BackupKind) -> str | None:
    matches = [item for item in list_backups() if item.kind == kind]
    return matches[0].id if matches else None


StepHook = Callable[[], None]


def run_backup_target(
    target: BackupTarget,
    *,
    on_step: StepHook | None = None,
) -> BackupRunResult:
    if target not in ("geotwin", "scorpio", "garage", "all"):
        raise ValueError(f"Unknown backup target: {target}")

    created: list[str] = []
    chunks: list[str] = []

    def _one(kind: BackupKind) -> None:
        if kind == "geotwin":
            chunks.append(_run_script("postgres_dump.sh", "postgres", "geotwin"))
        elif kind == "scorpio":
            chunks.append(_run_script("postgres_dump.sh", "scorpio-db", "scorpio"))
        else:
            chunks.append(_run_script("garage_archive.sh"))
        newest = _newest_backup_id(kind)
        if newest:
            created.append(newest)

    if target == "all":
        for kind in KIND_DIRS:
            _one(kind)
            if on_step:
                on_step()
    else:
        _one(target)

    return BackupRunResult(
        ok=True,
        target=target,
        created=created,
        output="\n".join(chunks).strip(),
    )


def run_restore(
    backup_id: str,
    service: RestoreService,
    *,
    on_step: StepHook | None = None,
) -> RestoreRunResult:
    path = validate_restore_request(backup_id, service)
    if on_step:
        on_step()
    if service == "garage":
        output = _run_script("garage_restore.sh", str(path))
    else:
        output = _run_script("postgres_restore.sh", str(path), service)
    return RestoreRunResult(
        ok=True,
        backup_id=backup_id,
        service=service,
        output=output,
    )