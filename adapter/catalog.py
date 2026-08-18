from __future__ import annotations

from typing import Any, Callable


def mount_catalog(add: Callable[..., None], catalog: Any) -> None:
    add("GET", "catalog.datasets", catalog, "list_datasets")
    add("GET", "catalog.dataset", catalog, "get_dataset")
