"""Apply trained residual models onto neighbourhood grids."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Iterable

import pandas as pd

from ml.data.schema import PRIMARY_POLLUTANT_COLUMNS
from ml.downscaling.features import FEATURE_COLUMNS, attach_covariates
from ml.downscaling.grid import build_neighbourhood_grid
from ml.downscaling.model import load_residual_models, predict_residuals
from ml.downscaling.reference import (
    cams_baseline_at_pilot,
    cams_baseline_from_frame,
    load_cams_baseline_lookup,
)


def downscale_to_grid(
    *,
    model_path,
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski"),
    grid_deg: float = 0.01,
    pollutants: tuple[str, ...] = PRIMARY_POLLUTANT_COLUMNS,
    observed_at: datetime | None = None,
    observation_times: Iterable[datetime] | None = None,
    hour_index: int = 12,
    use_synthetic_covariates: bool = False,
    cams_frame: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Produce neighbourhood AQ estimates = CAMS baseline + predicted residual.

    When ``observation_times`` is provided, emits one prediction set per timestamp
    (required for temporal EEA validation pairing).
    """
    bundle = load_residual_models(model_path)
    grid = build_neighbourhood_grid(pilot_cases, grid_deg=grid_deg)
    featured = attach_covariates(grid, use_synthetic=use_synthetic_covariates)

    if observation_times is not None:
        stamps = list(observation_times)
    elif observed_at is not None:
        stamps = [observed_at]
    else:
        stamps = [datetime.now(UTC)]
    if not stamps:
        stamps = [datetime.now(UTC)]

    live_cams = cams_frame
    if live_cams is None and not use_synthetic_covariates:
        start = min(stamps)
        end = max(stamps)
        try:
            live_cams = load_cams_baseline_lookup(
                start=start,
                end=end,
                pilot_cases=pilot_cases,
            )
        except Exception:
            live_cams = pd.DataFrame()

    rows: list[dict[str, object]] = []
    for stamp in stamps:
        for pollutant in pollutants:
            residuals = predict_residuals(bundle, featured, pollutant=pollutant)
            for idx, row in enumerate(featured.itertuples(index=False)):
                pilot = str(getattr(row, "pilot_case"))
                if use_synthetic_covariates:
                    baseline = cams_baseline_at_pilot(
                        pilot,
                        pollutant=pollutant,
                        hour_index=hour_index if observed_at is None else stamp.hour,
                    )
                else:
                    baseline = cams_baseline_from_frame(
                        live_cams if live_cams is not None else pd.DataFrame(),
                        pilot_case=pilot,
                        pollutant=pollutant,
                        observed_at=stamp,
                        fallback=cams_baseline_at_pilot(
                            pilot,
                            pollutant=pollutant,
                            hour_index=stamp.hour if hasattr(stamp, "hour") else hour_index,
                        ),
                    )
                value = max(0.0, baseline + float(residuals[idx]))
                rows.append(
                    {
                        "cell_id": getattr(row, "cell_id"),
                        "pilot_case": pilot,
                        "municipality": getattr(row, "municipality"),
                        "longitude": float(getattr(row, "longitude")),
                        "latitude": float(getattr(row, "latitude")),
                        "west": float(getattr(row, "west")),
                        "south": float(getattr(row, "south")),
                        "east": float(getattr(row, "east")),
                        "north": float(getattr(row, "north")),
                        "observed_at": stamp,
                        "pollutant": pollutant,
                        "cams_baseline": baseline,
                        "residual": float(residuals[idx]),
                        "value": value,
                        **{col: float(getattr(row, col)) for col in FEATURE_COLUMNS},
                    },
                )
    return pd.DataFrame(rows)


def grid_to_geojson(frame: pd.DataFrame, *, pollutant: str = "pm25") -> dict:
    """Export one pollutant as a GeoJSON FeatureCollection of cell centroids."""
    subset = frame[frame["pollutant"] == pollutant] if "pollutant" in frame.columns else frame
    if "observed_at" in subset.columns and not subset.empty:
        latest = subset["observed_at"].max()
        subset = subset[subset["observed_at"] == latest]
    features = []
    for row in subset.itertuples(index=False):
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(row.longitude), float(row.latitude)],
                },
                "properties": {
                    "cell_id": row.cell_id,
                    "pilot_case": row.pilot_case,
                    "municipality": row.municipality,
                    "pollutant": pollutant,
                    "value": float(row.value),
                    "cams_baseline": float(row.cams_baseline),
                    "residual": float(row.residual),
                },
            },
        )
    return {"type": "FeatureCollection", "features": features}
