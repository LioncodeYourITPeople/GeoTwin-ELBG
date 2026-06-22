"""Health checks for hosted platform services (not upstream data APIs)."""

from __future__ import annotations

from functools import lru_cache

import httpx
from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

DependencyStatus = str  # "ok" | "unavailable" | "not_configured"


class PlatformSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    edc_management_url: str | None = Field(
        default=None,
        validation_alias="EDC_MANAGEMENT_URL",
    )
    edc_api_key: str | None = Field(default=None, validation_alias="EDC_API_KEY")
    timeout: float = Field(default=10.0, validation_alias="PLATFORM_HEALTH_TIMEOUT")

    @computed_field
    @property
    def edc_is_configured(self) -> bool:
        return bool(self.edc_management_url and self.edc_management_url.strip())


@lru_cache
def get_platform_settings() -> PlatformSettings:
    return PlatformSettings()


async def _ping_edc(settings: PlatformSettings) -> None:
    headers: dict[str, str] = {}
    if settings.edc_api_key:
        headers["X-Api-Key"] = settings.edc_api_key
    async with httpx.AsyncClient(
        base_url=settings.edc_management_url,
        timeout=settings.timeout,
        headers=headers,
    ) as client:
        for path in ("/health", "/management/health", "/"):
            response = await client.get(path)
            if response.status_code < 400:
                return
        response.raise_for_status()


async def _dependency_status(
    *,
    configured: bool,
    ping_coro,
) -> DependencyStatus:
    if not configured:
        return "not_configured"
    try:
        await ping_coro()
    except Exception:
        return "unavailable"
    return "ok"


async def check_platform_dependencies() -> dict[str, DependencyStatus]:
    settings = get_platform_settings()
    edc_status = await _dependency_status(
        configured=settings.edc_is_configured,
        ping_coro=lambda: _ping_edc(settings),
    )
    return {"edc": edc_status}
