"""Contract error envelope: ``{ "detail": { "code", "message" } }``."""

from __future__ import annotations

from typing import Any


class TwinError(Exception):
    """Raised by handlers to produce a Twin Manager-compatible HTTP error."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        detail: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.detail = detail

    def as_detail(self) -> dict[str, Any]:
        body: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.detail is not None:
            body["detail"] = self.detail
        return body
