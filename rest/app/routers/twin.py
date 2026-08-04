"""Public twin self-description for Twin Manager registration."""

from typing import Any

from fastapi import APIRouter

from app.twin_descriptor import build_twin_descriptor

router = APIRouter(tags=["twin"])


@router.get("/twin")
async def twin_self_description() -> dict[str, Any]:
    """Return twin-manager.v0 descriptor (public; used for registration probes)."""
    return build_twin_descriptor()
