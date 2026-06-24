"""Garage listing helpers for ML dataset source loaders."""

from __future__ import annotations

from files.service import StoredObjectMetadata, list_objects_by_prefix


async def list_all_objects_by_prefix(prefix: str) -> list[StoredObjectMetadata]:
    """List all object keys under a prefix (no cap)."""
    return await list_objects_by_prefix(prefix, limit=None)
