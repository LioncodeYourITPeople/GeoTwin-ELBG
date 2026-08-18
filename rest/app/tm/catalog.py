"""DCAT catalog datasets."""

from __future__ import annotations

from typing import Any

from adapter import TmContext, TwinError

from app.routers import catalog as catalog_mod
from app.tm.deps import query_str, require_user, tm_session
from app.tm_normalize import dump, to_tm_dataset


class Catalog:
    async def list_datasets(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
            product = await catalog_mod.list_all_datasets(
                user=user,
                session=session,
                q=query_str(ctx, "q"),
                theme=query_str(ctx, "theme"),
                format=None,
                pilot_case=query_str(ctx, "pilot_case"),
                upstream_source=query_str(ctx, "upstream_source"),
            )
        items = [to_tm_dataset(dump(ds)) for ds in product.items]
        return {"items": items, "total": product.total}

    async def get_dataset(self, ctx: TmContext, dataset_id: str) -> dict[str, Any]:
        from catalog.dcat import AccessLevel, get_dataset
        from sharing.access import can_access_dataset

        user = require_user(ctx)
        dataset = get_dataset(dataset_id)
        if dataset is None or dataset.access_level == AccessLevel.CONFIDENTIAL:
            raise TwinError(404, "not_found", f"Dataset not found: {dataset_id}")
        if dataset.access_level != AccessLevel.OPEN:
            async with tm_session() as session:
                decision = await can_access_dataset(session, user, dataset.id)
            if not decision.allowed:
                raise TwinError(404, "not_found", f"Dataset not found: {dataset_id}")
        return to_tm_dataset(dump(catalog_mod._serialize_dataset(dataset)))
