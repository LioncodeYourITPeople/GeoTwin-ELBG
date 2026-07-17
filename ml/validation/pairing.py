"""Pair EEA reference measurements with downscaled neighbourhood predictions."""

from __future__ import annotations

import numpy as np
import pandas as pd


def _haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    radius = 6371.0
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlambda = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlambda / 2) ** 2
    return float(2 * radius * np.arcsin(np.sqrt(a)))


def pair_reference_to_predictions(
    reference: pd.DataFrame,
    predictions: pd.DataFrame,
    *,
    max_distance_km: float = 15.0,
) -> pd.DataFrame:
    """Nearest-cell join for matching pollutant rows (LabGeo station validation)."""
    required_ref = {"station_id", "pollutant", "value", "longitude", "latitude", "pilot_case"}
    required_pred = {"cell_id", "pollutant", "value", "longitude", "latitude", "pilot_case", "cams_baseline"}
    if not required_ref.issubset(reference.columns):
        raise ValueError(f"reference missing columns: {sorted(required_ref - set(reference.columns))}")
    if not required_pred.issubset(predictions.columns):
        raise ValueError(f"predictions missing columns: {sorted(required_pred - set(predictions.columns))}")

    # Use a single spatial snapshot of predictions (latest observed_at if present).
    pred = predictions.copy()
    if "observed_at" in pred.columns:
        latest = pred["observed_at"].max()
        pred = pred[pred["observed_at"] == latest]

    pairs: list[dict[str, object]] = []
    for row in reference.itertuples(index=False):
        pollutant = str(getattr(row, "pollutant"))
        pilot = str(getattr(row, "pilot_case"))
        candidates = pred[(pred["pollutant"] == pollutant) & (pred["pilot_case"] == pilot)]
        if candidates.empty:
            candidates = pred[pred["pollutant"] == pollutant]
        if candidates.empty:
            continue

        best_idx = None
        best_dist = float("inf")
        ref_lon = float(getattr(row, "longitude"))
        ref_lat = float(getattr(row, "latitude"))
        for idx, cand in candidates.iterrows():
            dist = _haversine_km(ref_lon, ref_lat, float(cand["longitude"]), float(cand["latitude"]))
            if dist < best_dist:
                best_dist = dist
                best_idx = idx
        if best_idx is None or best_dist > max_distance_km:
            continue

        cand = candidates.loc[best_idx]
        ref_value = float(getattr(row, "value"))
        pred_value = float(cand["value"])
        cams_value = float(cand["cams_baseline"])
        pairs.append(
            {
                "station_id": getattr(row, "station_id"),
                "pilot_case": pilot,
                "pollutant": pollutant,
                "observed_at": getattr(row, "observed_at", None),
                "reference_value": ref_value,
                "downscaled_value": pred_value,
                "cams_baseline": cams_value,
                "error_downscaled": pred_value - ref_value,
                "error_cams": cams_value - ref_value,
                "distance_km": best_dist,
                "cell_id": cand["cell_id"],
            },
        )

    return pd.DataFrame(pairs)
