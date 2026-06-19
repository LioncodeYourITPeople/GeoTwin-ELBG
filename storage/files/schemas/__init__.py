"""Pydantic models for stored objects (not HTTP response shapes)."""

from pydantic import BaseModel, Field


class StoredObjectMetadata(BaseModel):
    key: str
    content_type: str = "application/octet-stream"
    content_length: int | None = None
    public_url: str | None = None


class StoredObjectRef(BaseModel):
    key: str
    public_url: str | None = None
    bucket: str = Field(description="Garage bucket name")
