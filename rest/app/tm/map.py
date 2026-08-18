"""Map layers, stations, heatmap, vectors, and raster tiles."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from adapter import BinaryResult, TmContext, TwinError
from catalog.map_layers import get_map_layer, layer_to_dict
from db.raster_layers import get_raster_layer
from map.raster_tiles import render_raster_tile_png
from map.vectors import fetch_vector_geojson
from sources.pilot_regions import PILOT_REGIONS

from app.routers import broker as broker_mod
from app.routers import layers as layers_mod
from app.routers.map import list_map_layers
from app.tm.deps import query_int, query_str, require_user, tm_request_path, tm_session
from app.tm_normalize import (
    coords_from_entity,
    dump,
    entity_name,
    entity_pilot,
    metric_from_entity,
    to_tm_map_layer,
)


class Map:
    async def list_layers(self, ctx: TmContext) -> dict[str, Any]:
        """Overlay catalog at ``/map/layers``; PostGIS rasters at ``/layers``.

        The vendored adapter binds both paths to this method. Twin Manager's map
        UI still reads Sentinel/openEO composites from ``GET /api/tm/layers``.
        """
        path = tm_request_path().rstrip("/")
        if path.endswith("/map/layers") or not path.endswith("/layers"):
            return await self._overlay_catalog(ctx)
        return await self._raster_catalog(ctx)

    async def _overlay_catalog(self, ctx: TmContext) -> dict[str, Any]:
        require_user(ctx)
        product = await list_map_layers(
            group=query_str(ctx, "group"),
            pilot_region=query_str(ctx, "pilot_region"),
            kind=query_str(ctx, "kind"),
        )
        items = [to_tm_map_layer(dict(layer)) for layer in (product.get("items") or [])]
        return {"items": items, "total": len(items), "layer_groups": product.get("layer_groups")}

    async def _raster_catalog(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        async with tm_session() as session:
            product = await layers_mod.read_layers(
                _user=user,
                indicator=query_str(ctx, "indicator"),
                pilot_region=query_str(ctx, "pilot_region"),
                limit=query_int(ctx, "limit", 50, ge=1, le=200),
                session=session,
            )
        return dump(product)

    async def get_layer(self, ctx: TmContext, layer_id: str) -> dict[str, Any]:
        require_user(ctx)
        layer = get_map_layer(layer_id)
        if layer is None:
            raise TwinError(404, "not_found", "Layer not found")
        return to_tm_map_layer(layer_to_dict(layer))

    async def stations(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        type_q = query_str(ctx, "type") or "AirQualityObserved,PointOfInterest"
        types = [t.strip() for t in type_q.split(",") if t.strip()] or [
            "AirQualityObserved",
            "PointOfInterest",
        ]
        pilot_case = query_str(ctx, "pilotCase")
        items: list[dict[str, Any]] = []
        async with tm_session() as session:
            for entity_type in types:
                try:
                    entities = await broker_mod.list_entities(
                        user=user,
                        session=session,
                        type=entity_type,
                        id=None,
                        attrs=None,
                        q=None,
                        limit=200,
                        offset=None,
                        geometry=None,
                        georel=None,
                        coordinates=None,
                        geoproperty=None,
                        timerel=None,
                        timeAt=None,
                        endTimeAt=None,
                    )
                except HTTPException:
                    continue
                for entity in entities:
                    coords = coords_from_entity(entity)
                    if coords is None:
                        continue
                    lon, lat = coords
                    pilot = entity_pilot(entity)
                    if pilot_case and pilot and pilot != pilot_case:
                        continue
                    items.append(
                        {
                            "id": entity.get("id"),
                            "name": entity_name(entity),
                            "type": entity.get("type") or entity_type,
                            "lon": lon,
                            "lat": lat,
                            "pilotCase": pilot,
                        }
                    )
        return {"items": items}

    async def heatmap(self, ctx: TmContext) -> dict[str, Any]:
        user = require_user(ctx)
        metric = query_str(ctx, "metric")
        if not metric:
            raise TwinError(422, "invalid_query", "metric is required")
        from_ = query_str(ctx, "from")
        to = query_str(ctx, "to")
        pilot_case = query_str(ctx, "pilotCase")
        items: list[dict[str, Any]] = []
        try:
            async with tm_session() as session:
                entities = await broker_mod.list_entities(
                    user=user,
                    session=session,
                    type="AirQualityObserved",
                    id=None,
                    attrs=None,
                    q=None,
                    limit=200,
                    offset=None,
                    geometry=None,
                    georel=None,
                    coordinates=None,
                    geoproperty=None,
                    timerel=None,
                    timeAt=None,
                    endTimeAt=None,
                )
        except HTTPException:
            entities = []
        for entity in entities:
            coords = coords_from_entity(entity)
            if coords is None:
                continue
            value = metric_from_entity(entity, metric)
            if value is None:
                continue
            pilot = entity_pilot(entity)
            if pilot_case and pilot and pilot != pilot_case:
                continue
            items.append({"lon": coords[0], "lat": coords[1], "value": value})
        return {
            "metric": metric,
            "from": from_,
            "to": to,
            "items": items,
        }

    async def basemap(self, ctx: TmContext) -> dict[str, Any]:
        require_user(ctx)
        pilot_case = query_str(ctx, "pilotCase")
        region = next(
            (r for r in PILOT_REGIONS if r.region_id == (pilot_case or "nestos")),
            PILOT_REGIONS[0],
        )
        bbox = [region.bbox.west, region.bbox.south, region.bbox.east, region.bbox.north]
        center = [
            (region.bbox.west + region.bbox.east) / 2,
            (region.bbox.south + region.bbox.north) / 2,
        ]
        return {"center": center, "zoom": 11, "bbox": bbox}

    async def vectors(self, ctx: TmContext, layer_id: str) -> dict[str, Any]:
        require_user(ctx)
        async with tm_session() as session:
            try:
                return await fetch_vector_geojson(session, layer_id)
            except KeyError as exc:
                raise TwinError(404, "not_found", str(exc)) from exc
            except ValueError as exc:
                raise TwinError(400, "invalid_query", str(exc)) from exc

    async def raster_tile(
        self, ctx: TmContext, layer_id: str, z: str, x: str, y: str
    ) -> BinaryResult:
        require_user(ctx)
        try:
            layer_pk = int(layer_id)
            zi, xi, yi = int(z), int(x), int(y)
        except ValueError as exc:
            raise TwinError(400, "invalid_path", "Invalid tile coordinates") from exc
        if zi < 0 or xi < 0 or yi < 0:
            raise TwinError(400, "invalid_path", "Invalid tile coordinates")
        async with tm_session() as session:
            try:
                layer = await get_raster_layer(session, layer_pk)
            except Exception as exc:
                raise TwinError(503, "unavailable", f"Raster tile unavailable: {exc}") from exc
        if layer is None:
            raise TwinError(404, "not_found", f"Raster layer not found: {layer_id}")
        try:
            png = await render_raster_tile_png(layer, zi, xi, yi)
        except ValueError as exc:
            raise TwinError(400, "invalid_query", str(exc)) from exc
        except Exception as exc:
            raise TwinError(503, "unavailable", f"Raster tile unavailable: {exc}") from exc
        return BinaryResult(
            png,
            media_type="image/png",
            headers={"Cache-Control": "public, max-age=300"},
        )
