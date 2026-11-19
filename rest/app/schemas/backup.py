"""Backup inventory and job enqueue request/response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

BackupKind = Literal["geotwin", "scorpio", "garage"]
BackupTarget = Literal["geotwin", "scorpio", "garage", "all"]
RestoreService = Literal["postgres", "scorpio-db", "garage"]


class BackupFileItem(BaseModel):
    id: str
    kind: BackupKind
    size_bytes: int
    modified_at: datetime


class BackupInventoryResponse(BaseModel):
    items: list[BackupFileItem]
    backups_root_display: str = Field(
        description="Human-friendly backups root (e.g. .geotwin/backups/)",
    )


class BackupRunRequest(BaseModel):
    target: BackupTarget


class BackupRestoreRequest(BaseModel):
    backup_id: str
    service: RestoreService
    confirm: bool = False
    phrase: str = ""