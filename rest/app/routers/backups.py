"""Admin backup inventory and restore job enqueue routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from auth.models import User
from app.core.config import get_settings
from app.dependencies.roles import RequireAdmin
from app.schemas.backup import (
    BackupInventoryResponse,
    BackupFileItem,
    BackupRestoreRequest,
    BackupRunRequest,
)
from app.schemas.jobs import JobEnqueueResponse
from backup.service import (
    RESTORE_PHRASES,
    list_backups,
    validate_restore_request,
)
from geotwin_paths import relative_path, backups_dir

router = APIRouter()


def _require_backup_api() -> None:
    if not get_settings().backup_api_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Backup API is disabled (set GEOTWIN_BACKUP_API=1 on the API host)",
        )


@router.get("/backups", response_model=BackupInventoryResponse)
async def read_backup_inventory(
    _user: Annotated[User, Depends(RequireAdmin)],
    _: Annotated[None, Depends(_require_backup_api)],
) -> BackupInventoryResponse:
    items = [
        BackupFileItem(
            id=item.id,
            kind=item.kind,
            size_bytes=item.size_bytes,
            modified_at=item.modified_at,
        )
        for item in list_backups()
    ]
    return BackupInventoryResponse(
        items=items,
        backups_root_display=relative_path(backups_dir()) + "/",
    )


@router.post("/backups/run", response_model=JobEnqueueResponse)
async def enqueue_backup_run(
    body: BackupRunRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    _: Annotated[None, Depends(_require_backup_api)],
) -> JobEnqueueResponse:
    from tasks.backup import run_backup

    job_id = await run_backup.defer_async(target=body.target)
    return JobEnqueueResponse(
        job_id=job_id,
        task="backup:run_backup",
        action=body.target,
    )


@router.post("/backups/restore", response_model=JobEnqueueResponse)
async def enqueue_backup_restore(
    body: BackupRestoreRequest,
    _user: Annotated[User, Depends(RequireAdmin)],
    _: Annotated[None, Depends(_require_backup_api)],
) -> JobEnqueueResponse:
    if not body.confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmation required: set confirm=true",
        )
    expected = RESTORE_PHRASES.get(body.service)
    if expected is None or body.phrase.strip() != expected:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Confirmation required: set confirm=true and phrase={expected!r}",
        )
    try:
        validate_restore_request(body.backup_id.strip(), body.service)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    from tasks.backup import run_restore

    job_id = await run_restore.defer_async(
        payload={"backup_id": body.backup_id.strip(), "service": body.service},
    )
    return JobEnqueueResponse(
        job_id=job_id,
        task="backup:run_restore",
        action=body.service,
    )