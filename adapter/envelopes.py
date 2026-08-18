"""Shared v2 response helpers."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExtraModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class OptionItem(ExtraModel):
    id: str
    label: str
    description: str | None = None
    group: str | None = None


class ListEnvelope(ExtraModel):
    items: list[Any] = Field(default_factory=list)
    total: int | None = None


class Accepted(ExtraModel):
    accepted: bool = True


class BinaryResult:
    """File / PNG / CSV payload returned from a handler."""

    def __init__(
        self,
        content: bytes,
        media_type: str = "application/octet-stream",
        *,
        headers: dict[str, str] | None = None,
        status_code: int = 200,
        filename: str | None = None,
    ) -> None:
        self.content = content
        self.media_type = media_type
        self.headers = headers or {}
        self.status_code = status_code
        self.filename = filename


class FileHead:
    """HEAD /api/tm/files/{key} metadata."""

    def __init__(
        self,
        *,
        content_length: int | None = None,
        content_type: str = "application/octet-stream",
        status_code: int = 200,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.content_length = content_length
        self.content_type = content_type
        self.status_code = status_code
        self.headers = headers or {}


class JsonResult:
    """JSON body with a non-default status (201/202)."""

    def __init__(self, data: Any, status_code: int = 200) -> None:
        self.data = data
        self.status_code = status_code


class NoContent:
    def __init__(self, status_code: int = 204) -> None:
        self.status_code = status_code
