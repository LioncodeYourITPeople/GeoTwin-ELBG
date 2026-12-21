"""Generate and store municipal analytics reports."""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import User
from auth.pilot_scope import allowed_pilot_cases, municipality_label
from files.service import garage_is_configured, get_object_stream, list_objects_by_prefix, upload_object
from sources.pilot_regions import PILOT_REGIONS

from app.platform_analytics import (
    DEFAULT_ANALYTICS_WINDOW_DAYS,
    PlatformAnalyticsResponse,
    build_platform_analytics,
)

REPORT_MANIFEST_KEY = "reports/manifest.json"
REPORT_PREFIX = "reports"


class MunicipalReportEntry(BaseModel):
    report_id: str
    pilot_case: str
    municipality: str
    report_type: str
    generated_at: str
    storage_key: str
    content_type: str
    size_bytes: int


class MunicipalReportListResponse(BaseModel):
    items: list[MunicipalReportEntry]


def _report_storage_key(pilot_case: str, generated_at: datetime) -> str:
    stamp = generated_at.strftime("%Y-%m-%d")
    return f"{REPORT_PREFIX}/{pilot_case}/{stamp}/municipal-summary.csv"


def _analytics_to_csv(analytics: PlatformAnalyticsResponse, pilot_case: str) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["GeoTwin municipal analytics report"])
    writer.writerow(["Generated at", datetime.now(UTC).isoformat()])
    writer.writerow(["Pilot case", pilot_case])
    writer.writerow(["Municipality", municipality_label(pilot_case)])
    writer.writerow([])

    writer.writerow(["Summary KPIs"])
    writer.writerow(["Metric", "Value"])
    writer.writerow(["Raster layers", analytics.summary.total_layers])
    writer.writerow(["Historized observations", analytics.summary.total_historized_observations])
    writer.writerow(["Live entities", analytics.summary.live_entities])
    writer.writerow([])

    writer.writerow(["Regional comparison"])
    writer.writerow(
        [
            "Municipality",
            "PM2.5 avg",
            "NO2 avg",
            "PM10 avg",
            "O3 avg",
            "Observations",
            "Raster layers",
            "Live entities",
            "Vulnerability avg",
        ],
    )
    for row in analytics.regional_comparison:
        if row.pilot_case != pilot_case and len(analytics.allowed_pilot_cases) == 1:
            if row.pilot_case != pilot_case:
                continue
        writer.writerow(
            [
                row.municipality,
                row.pm25_avg if row.pm25_avg is not None else "",
                row.no2_avg if row.no2_avg is not None else "",
                row.pm10_avg if row.pm10_avg is not None else "",
                row.o3_avg if row.o3_avg is not None else "",
                row.observations,
                row.raster_layers,
                row.live_entities,
                row.vulnerability_avg if row.vulnerability_avg is not None else "",
            ],
        )
    writer.writerow([])

    writer.writerow(["Observation trend (last 14 days)"])
    writer.writerow(["Date", "Municipality", "Observations"])
    for point in analytics.regional_observation_trends:
        if point.category != pilot_case and len(analytics.allowed_pilot_cases) == 1:
            continue
        writer.writerow([point.name, point.region, point.value])

    return buffer.getvalue().encode("utf-8")


async def _load_manifest() -> list[dict[str, Any]]:
    if not garage_is_configured():
        return []
    try:
        _, chunks = await get_object_stream(REPORT_MANIFEST_KEY)
        body = b"".join([chunk async for chunk in chunks])
        payload = json.loads(body.decode("utf-8"))
        if isinstance(payload, list):
            return payload
    except Exception:
        return []
    return []


async def _save_manifest(entries: list[dict[str, Any]]) -> None:
    if not garage_is_configured():
        return
    body = json.dumps(entries, indent=2).encode("utf-8")
    await upload_object(REPORT_MANIFEST_KEY, body, "application/json")


async def generate_municipal_report(
    session: AsyncSession,
    user: User,
    *,
    pilot_case: str | None = None,
) -> MunicipalReportEntry:
    allowed = allowed_pilot_cases(user)
    target = pilot_case or (allowed[0] if allowed else PILOT_REGIONS[0].region_id)
    if target not in allowed:
        raise PermissionError(f"Access denied for pilot case '{target}'")

    analytics = await build_platform_analytics(session, user)
    generated_at = datetime.now(UTC)
    csv_body = _analytics_to_csv(analytics, target)
    storage_key = _report_storage_key(target, generated_at)
    await upload_object(storage_key, csv_body, "text/csv")

    entry = MunicipalReportEntry(
        report_id=f"{target}-{generated_at.strftime('%Y%m%dT%H%M%SZ')}",
        pilot_case=target,
        municipality=municipality_label(target),
        report_type="municipal-summary",
        generated_at=generated_at.isoformat(),
        storage_key=storage_key,
        content_type="text/csv",
        size_bytes=len(csv_body),
    )

    manifest = await _load_manifest()
    manifest.insert(0, entry.model_dump())
    manifest = manifest[:100]
    await _save_manifest(manifest)
    return entry


async def list_municipal_reports(
    user: User,
    *,
    pilot_case: str | None = None,
    limit: int = 20,
) -> MunicipalReportListResponse:
    allowed = set(allowed_pilot_cases(user))
    manifest = await _load_manifest()
    items: list[MunicipalReportEntry] = []
    for raw in manifest:
        try:
            entry = MunicipalReportEntry.model_validate(raw)
        except Exception:
            continue
        if entry.pilot_case not in allowed:
            continue
        if pilot_case and entry.pilot_case != pilot_case:
            continue
        items.append(entry)
        if len(items) >= limit:
            break

    if items or not garage_is_configured():
        return MunicipalReportListResponse(items=items)

    prefix = f"{REPORT_PREFIX}/"
    objects = await list_objects_by_prefix(prefix, limit=200)
    for obj in objects:
        key = getattr(obj, "key", None) or getattr(obj, "Key", None)
        if not isinstance(key, str) or not key.endswith(".csv"):
            continue
        parts = key.split("/")
        if len(parts) < 4:
            continue
        case = parts[1]
        if case not in allowed:
            continue
        if pilot_case and case != pilot_case:
            continue
        items.append(
            MunicipalReportEntry(
                report_id=key.replace("/", "-"),
                pilot_case=case,
                municipality=municipality_label(case),
                report_type="municipal-summary",
                generated_at=datetime.now(UTC).isoformat(),
                storage_key=key,
                content_type="text/csv",
                size_bytes=getattr(obj, "size", 0) or 0,
            ),
        )
        if len(items) >= limit:
            break

    return MunicipalReportListResponse(items=items)


async def export_analytics_csv(
    session: AsyncSession,
    user: User,
    *,
    pilot_case: str | None = None,
    days: int = DEFAULT_ANALYTICS_WINDOW_DAYS,
) -> tuple[bytes, str]:
    allowed = allowed_pilot_cases(user)
    target = pilot_case or (allowed[0] if allowed else PILOT_REGIONS[0].region_id)
    if target not in allowed:
        raise PermissionError(f"Access denied for pilot case '{target}'")

    analytics = await build_platform_analytics(session, user, days=days)
    body = _analytics_to_csv(analytics, target)
    filename = f"geotwin-{target}-analytics-{datetime.now(UTC).strftime('%Y%m%d')}.csv"
    return body, filename
