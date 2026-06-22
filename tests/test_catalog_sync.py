from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from catalog.ckan_client import CkanClient, CkanError
from catalog.dcat import get_dataset
from catalog.sync import sync_dataset


def test_ckan_client_upsert_package_creates_when_missing():
    client = CkanClient("http://ckan.local", "test-key")
    client.package_show = MagicMock(return_value=None)  # type: ignore[method-assign]
    client.package_create = MagicMock(return_value={"id": "pkg-1", "name": "demo"})  # type: ignore[method-assign]

    result = client.upsert_package({"name": "demo", "title": "Demo"})
    assert result["id"] == "pkg-1"
    client.package_create.assert_called_once()


def test_ckan_client_upsert_package_patches_when_existing():
    client = CkanClient("http://ckan.local", "test-key")
    client.package_show = MagicMock(return_value={"id": "pkg-1", "name": "demo"})  # type: ignore[method-assign]
    client.package_patch = MagicMock(return_value={"id": "pkg-1", "name": "demo"})  # type: ignore[method-assign]
    client.package_create = MagicMock()  # type: ignore[method-assign]

    result = client.upsert_package({"name": "demo", "title": "Demo"})
    assert result["name"] == "demo"
    client.package_patch.assert_called_once()
    client.package_create.assert_not_called()


def test_sync_dataset_dry_run_does_not_call_ckan():
    dataset = get_dataset("geotwin-eurostat-demographics")
    assert dataset is not None
    client = MagicMock(spec=CkanClient)
    sync_dataset(client, dataset, owner_org="geotwin", dry_run=True)
    client.upsert_package.assert_not_called()


def test_ckan_client_from_settings_requires_config(monkeypatch):
    monkeypatch.delenv("CKAN_BASE_URL", raising=False)
    monkeypatch.delenv("CKAN_API_KEY", raising=False)
    with pytest.raises(CkanError):
        CkanClient.from_settings()
