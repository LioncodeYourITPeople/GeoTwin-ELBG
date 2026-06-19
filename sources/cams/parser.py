from __future__ import annotations

import io
import zipfile
from datetime import UTC, datetime
from typing import Any

from sources.cams.models import CamsObservation
from sources.cams.pilot import PILOT_SITES, PilotSite
from sources.exceptions import SourceOperationError

POLLUTANT_ALIASES: dict[str, tuple[str, ...]] = {
    "pm25": ("pm2p5", "pm25", "particulate_matter_2.5um"),
    "pm10": ("pm10", "particulate_matter_10um"),
    "no2": ("no2", "nitrogen_dioxide"),
    "o3": ("go3", "o3", "ozone"),
    "so2": ("so2", "sulphur_dioxide"),
}


def _open_netcdf_dataset(netcdf4, payload: bytes):
    return netcdf4.Dataset("in-memory", memory=payload)


def _coord_values(dataset, names: tuple[str, ...]) -> Any | None:
    for name in names:
        if name in dataset.variables:
            return dataset.variables[name][:]
    return None


def _nearest_index(values, target: float) -> int:
    import numpy as np

    array = np.asarray(values, dtype=float)
    return int(np.abs(array - target).argmin())


def _valid_value(variable, value: float) -> bool:
    for attr in ("_FillValue", "missing_value"):
        if attr in variable.ncattrs() and value == variable.getncattr(attr):
            return False
    return True


def _sample_variable(
    dataset,
    variable_names: tuple[str, ...],
    lat_idx: int,
    lon_idx: int,
) -> float | None:
    for name in variable_names:
        if name not in dataset.variables:
            continue
        variable = dataset.variables[name]
        data = variable[:]
        if data.ndim == 0:
            candidate = float(data)
        elif data.ndim == 2:
            candidate = float(data[lat_idx, lon_idx])
        elif data.ndim == 3:
            candidate = float(data[0, lat_idx, lon_idx])
        elif data.ndim == 4:
            candidate = float(data[0, 0, lat_idx, lon_idx])
        else:
            continue
        if _valid_value(variable, candidate):
            return candidate
    return None


def _sample_site_from_dataset(dataset, site: PilotSite) -> dict[str, float | None]:
    latitudes = _coord_values(dataset, ("latitude", "lat"))
    longitudes = _coord_values(dataset, ("longitude", "lon"))
    if latitudes is None or longitudes is None:
        return {}

    lat_idx = _nearest_index(latitudes, site.latitude)
    lon_idx = _nearest_index(longitudes, site.longitude)

    values: dict[str, float | None] = {}
    for pollutant, aliases in POLLUTANT_ALIASES.items():
        values[pollutant] = _sample_variable(dataset, aliases, lat_idx, lon_idx)
    return values


def _iter_netcdf_datasets(data: bytes):
    try:
        import netCDF4
    except ImportError as exc:  # pragma: no cover
        raise SourceOperationError(
            "netCDF4 is required to parse CAMS downloads. "
            "Install project requirements with: make install",
        ) from exc

    if data[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = [name for name in archive.namelist() if name.endswith(".nc")]
            if not members:
                raise SourceOperationError("CAMS download did not contain a NetCDF file")
            for member in members:
                with archive.open(member) as handle:
                    dataset = _open_netcdf_dataset(netCDF4, handle.read())
                    try:
                        yield dataset
                    finally:
                        dataset.close()
        return

    dataset = _open_netcdf_dataset(netCDF4, data)
    try:
        yield dataset
    finally:
        dataset.close()


def parse_pilot_observations(
    data: bytes,
    *,
    observed_at: datetime | None = None,
) -> list[CamsObservation]:
    """Extract pollutant values at pilot municipality coordinates."""
    timestamp = observed_at or datetime.now(UTC)
    merged: dict[str, dict[str, float | None]] = {
        site.site_id: {
            "pm25": None,
            "pm10": None,
            "no2": None,
            "o3": None,
            "so2": None,
        }
        for site in PILOT_SITES
    }

    found_coordinates = False
    for dataset in _iter_netcdf_datasets(data):
        for site in PILOT_SITES:
            sampled = _sample_site_from_dataset(dataset, site)
            if sampled:
                found_coordinates = True
            for pollutant, value in sampled.items():
                if value is not None:
                    merged[site.site_id][pollutant] = value

    if not found_coordinates:
        raise SourceOperationError(
            "CAMS NetCDF download did not contain latitude/longitude coordinates",
        )

    observations: list[CamsObservation] = []
    for site in PILOT_SITES:
        values = merged[site.site_id]
        observations.append(
            CamsObservation(
                site_id=site.site_id,
                municipality=site.municipality,
                longitude=site.longitude,
                latitude=site.latitude,
                pm25=values["pm25"],
                pm10=values["pm10"],
                no2=values["no2"],
                o3=values["o3"],
                so2=values["so2"],
                observed_at=timestamp,
            ),
        )
    return observations
