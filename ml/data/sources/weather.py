"""Load CAMS meteorology aligned to pollution timestamps."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from sources.cams.models import (
    build_pilot_meteorology_request,
    resolve_cams_forecast_slot_for_date,
)
from sources.cams.parser import parse_pilot_meteorology
from sources.cams.service import cams_is_configured, retrieve_bytes
from sources.config import get_cams_settings

from ml.data.async_bridge import run_async
from ml.data.config import DatasetBuildConfig
from ml.data.sources.base import SITE_ID_TO_PILOT, rows_to_dataframe

logger = logging.getLogger(__name__)


def _cache_path(cache_dir: Path, date_str: str) -> Path:
    return cache_dir / "cams_met" / f"{date_str}.nc.zip"


async def _fetch_met_for_date(
    date_str: str,
    *,
    cache_dir: Path,
    observed_at: datetime,
) -> list[dict[str, Any]]:
    cache_file = _cache_path(cache_dir, date_str)
    cache_file.parent.mkdir(parents=True, exist_ok=True)

    if cache_file.exists():
        payload = cache_file.read_bytes()
    else:
        request_date, request_time = resolve_cams_forecast_slot_for_date(date_str)
        if request_date != date_str:
            logger.info(
                "CAMS meteorology: using forecast init %s %s for pollution date %s",
                request_date,
                request_time,
                date_str,
            )
        request = build_pilot_meteorology_request(
            date=request_date,
            time=request_time,
        )
        settings = get_cams_settings()
        payload = await retrieve_bytes(request, settings=settings)
        cache_file.write_bytes(payload)

    rows = parse_pilot_meteorology(payload, observed_at=observed_at)
    for row in rows:
        site_id = str(row.get("site_id", ""))
        row["pilot_case"] = SITE_ID_TO_PILOT.get(site_id, row.get("pilot_case"))
    return rows


async def load_meteorology_async(
    pollution: pd.DataFrame,
    config: DatasetBuildConfig,
) -> tuple[pd.DataFrame, list[str]]:
    if pollution.empty:
        return pd.DataFrame(), []

    warnings: list[str] = []
    if not cams_is_configured():
        warnings.append(
            "CAMS is not configured; meteorology columns will be empty",
        )
        return pd.DataFrame(), warnings

    unique_dates = sorted(
        {ts.date().isoformat() for ts in pollution["observed_at"].dt.to_pydatetime()},
    )
    rows: list[dict[str, Any]] = []
    for date_str in unique_dates:
        observed_at = datetime.fromisoformat(date_str).replace(
            hour=12,
            tzinfo=UTC,
        )
        try:
            day_rows = await _fetch_met_for_date(
                date_str,
                cache_dir=config.cache_dir,
                observed_at=observed_at,
            )
        except Exception as exc:
            logger.warning("CAMS meteorology fetch failed for %s: %s", date_str, exc)
            continue
        rows.extend(day_rows)

    if not rows:
        warnings.append("CAMS meteorology returned no rows")
        return pd.DataFrame(), warnings

    met_daily = rows_to_dataframe(rows)
    met_daily["date"] = met_daily["observed_at"].dt.date
    met_daily = met_daily.drop_duplicates(subset=["date", "pilot_case"], keep="last")

    pollution_keys = pollution[["observed_at", "pilot_case"]].copy()
    pollution_keys["date"] = pollution_keys["observed_at"].dt.date
    merged = pollution_keys.merge(
        met_daily[
            [
                "date",
                "pilot_case",
                "temperature",
                "relative_humidity",
                "wind_speed",
            ]
        ],
        on=["date", "pilot_case"],
        how="left",
    )
    for column in ("temperature", "relative_humidity", "wind_speed"):
        if column in merged.columns:
            merged[column] = pd.to_numeric(merged[column], errors="coerce")
    return merged.drop(columns=["date"]), warnings


def load_meteorology(
    pollution: pd.DataFrame,
    config: DatasetBuildConfig,
) -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []
    if pollution.empty:
        return pd.DataFrame(), warnings

    try:
        return run_async(load_meteorology_async(pollution, config))
    except Exception as exc:
        warnings.append(f"CAMS meteorology load failed: {exc}")
        return pd.DataFrame(), warnings
