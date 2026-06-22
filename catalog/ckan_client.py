"""CKAN Action API client for catalog synchronization."""

from __future__ import annotations

from typing import Any

import httpx

from catalog.dcat import CatalogSettings, get_catalog_settings


class CkanError(Exception):
    pass


class CkanClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    @classmethod
    def from_settings(cls, settings: CatalogSettings | None = None) -> CkanClient:
        cfg = settings or get_catalog_settings()
        if not cfg.ckan_base_url or not cfg.ckan_api_key:
            raise CkanError("CKAN_BASE_URL and CKAN_API_KEY must be configured")
        return cls(cfg.ckan_base_url, cfg.ckan_api_key)

    def _action(self, name: str, payload: dict[str, Any] | None = None) -> Any:
        response = httpx.post(
            f"{self.base_url}/api/3/action/{name}",
            json=payload or {},
            headers={"Authorization": self.api_key},
            timeout=self.timeout,
        )
        response.raise_for_status()
        body = response.json()
        if not body.get("success"):
            raise CkanError(body.get("error", f"CKAN action {name} failed"))
        return body["result"]

    def status_show(self) -> dict[str, Any]:
        response = httpx.get(
            f"{self.base_url}/api/3/action/status_show",
            timeout=self.timeout,
        )
        response.raise_for_status()
        body = response.json()
        if not body.get("success"):
            raise CkanError(body.get("error", "status_show failed"))
        return body["result"]

    def organization_show(self, org_id: str) -> dict[str, Any]:
        return self._action("organization_show", {"id": org_id})

    def package_show(self, package_id: str) -> dict[str, Any] | None:
        try:
            return self._action("package_show", {"id": package_id})
        except CkanError:
            return None

    def package_create(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._action("package_create", payload)

    def package_patch(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._action("package_patch", payload)

    def resource_create(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._action("resource_create", payload)

    def resource_update(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._action("resource_update", payload)

    def upsert_package(self, payload: dict[str, Any]) -> dict[str, Any]:
        existing = self.package_show(payload["name"])
        if existing is None:
            return self.package_create(payload)
        patch = {**payload, "id": existing["id"]}
        return self.package_patch(patch)

    def upsert_resource(
        self,
        package_name: str,
        resource: dict[str, Any],
    ) -> dict[str, Any]:
        package = self.package_show(package_name)
        if package is None:
            raise CkanError(f"Package not found: {package_name}")

        match_key = resource.get("url")
        for existing in package.get("resources", []):
            if existing.get("url") == match_key or existing.get("name") == resource.get("name"):
                update = {**resource, "id": existing["id"], "package_id": package["id"]}
                return self.resource_update(update)

        create = {**resource, "package_id": package["id"]}
        return self.resource_create(create)
