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

METEOROLOGY_ALIASES: dict[str, tuple[str, ...]] = {
    "temperature": ("t2m", "2m_temperature", "2t"),
    # CAMS model-level RH short name is ``r`` (not ``r2`` / 2m RH).
    "relative_humidity": ("r", "r2", "relative_humidity", "2m_relative_humidity"),
    "u_wind": ("u10", "10m_u_component_of_wind"),
    "v_wind": ("v10", "10m_v_component_of_wind"),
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


def _variable_units(variable) -> str | None:
    if "units" in variable.ncattrs():
        return str(variable.getncattr("units")).strip().lower()
    return None


# Standard surface air density (kg/m3) for converting mass mixing ratio (kg/kg) to
# mass concentration (ug/m3): C = q * rho_air.
_SURFACE_AIR_DENSITY_KG_M3 = 1.225

# Multipliers to convert a mass-concentration unit to micrograms per cubic metre.
# CAMS particulate fields are published in kg m**-3.
_MASS_CONCENTRATION_TO_UGM3: dict[str, float] = {
    "kgm-3": 1e9,
    "kgm3": 1e9,
    "gm-3": 1e6,
    "gm3": 1e6,
    "mgm-3": 1e3,
    "mgm3": 1e3,
    "ugm-3": 1.0,
    "ugm3": 1.0,
    "\u00b5gm-3": 1.0,
    "\u00b5gm3": 1.0,
}

# CAMS trace gases on model levels are mass mixing ratios (kg/kg), not kg/m3.
_MIXING_RATIO_TO_UGM3: dict[str, float] = {
    "kgkg-1": _SURFACE_AIR_DENSITY_KG_M3 * 1e9,
    "kgkg1": _SURFACE_AIR_DENSITY_KG_M3 * 1e9,
}


def _normalize_units(units: str | None) -> str | None:
    if units is None:
        return None
    return units.replace(" ", "").replace("**", "").replace("^", "").replace(".", "")


def _to_micrograms_per_m3(value: float, units: str | None) -> float:
    """Convert a CAMS reading to ug/m3 based on its NetCDF units.

    Particulates use mass concentration (kg/m3). Trace gases on model levels use
    mass mixing ratio (kg/kg) and need multiplication by surface air density.

    Unknown or absent units are left unchanged so that already-normalized inputs
    (and unit-less test fixtures) pass through untouched.
    """
    normalized = _normalize_units(units)
    if normalized is None:
        return value
    factor = _MASS_CONCENTRATION_TO_UGM3.get(normalized)
    if factor is not None:
        return value * factor
    factor = _MIXING_RATIO_TO_UGM3.get(normalized)
    return value * factor if factor is not None else value


def _sample_variable(
    dataset,
    variable_names: tuple[str, ...],
    lat_idx: int,
    lon_idx: int,
) -> tuple[float | None, str | None]:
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
        elif data.ndim == 5:
            candidate = float(data[0, 0, 0, lat_idx, lon_idx])
        else:
            continue
        if _valid_value(variable, candidate):
            return candidate, _variable_units(variable)
    return None, None


def _sample_site_pollutants(dataset, site: PilotSite) -> dict[str, float | None]:
    return _sample_site_variables(
        dataset,
        site,
        POLLUTANT_ALIASES,
        convert_to_ugm3=True,
    )


def _sample_site_meteorology(dataset, site: PilotSite) -> dict[str, float | None]:
    return _sample_site_variables(dataset, site, METEOROLOGY_ALIASES)


def _sample_site_variables(
    dataset,
    site: PilotSite,
    aliases: dict[str, tuple[str, ...]],
    *,
    convert_to_ugm3: bool = False,
) -> dict[str, float | None]:
    latitudes = _coord_values(dataset, ("latitude", "lat"))
    longitudes = _coord_values(dataset, ("longitude", "lon"))
    if latitudes is None or longitudes is None:
        return {}

    lat_idx = _nearest_index(latitudes, site.latitude)
    lon_idx = _nearest_index(longitudes, site.longitude)

    values: dict[str, float | None] = {}
    for field_name, field_aliases in aliases.items():
        value, units = _sample_variable(dataset, field_aliases, lat_idx, lon_idx)
        if value is not None and convert_to_ugm3:
            value = _to_micrograms_per_m3(value, units)
        values[field_name] = value
    return values


def _sample_site_from_dataset(dataset, site: PilotSite) -> dict[str, float | None]:
    return _sample_site_pollutants(dataset, site)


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


def merge_cams_observations(
    left: list[CamsObservation],
    right: list[CamsObservation],
) -> list[CamsObservation]:
    """Merge pollutant fields from two observation lists keyed by site id."""
    right_by_site = {item.site_id: item for item in right}
    merged: list[CamsObservation] = []
    for item in left:
        other = right_by_site.get(item.site_id)
        if other is None:
            merged.append(item)
            continue
        merged.append(
            CamsObservation(
                site_id=item.site_id,
                municipality=item.municipality,
                longitude=item.longitude,
                latitude=item.latitude,
                pm25=item.pm25 if item.pm25 is not None else other.pm25,
                pm10=item.pm10 if item.pm10 is not None else other.pm10,
                no2=item.no2 if item.no2 is not None else other.no2,
                o3=item.o3 if item.o3 is not None else other.o3,
                so2=item.so2 if item.so2 is not None else other.so2,
                observed_at=item.observed_at,
            ),
        )
    return merged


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


def _wind_speed(u: float | None, v: float | None) -> float | None:
    if u is None or v is None:
        return None
    return float((u**2 + v**2) ** 0.5)


def parse_pilot_meteorology(
    data: bytes,
    *,
    observed_at: datetime | None = None,
) -> list[dict[str, float | str | datetime | None]]:
    """Extract meteorology at pilot municipality coordinates."""
    timestamp = observed_at or datetime.now(UTC)
    merged: dict[str, dict[str, float | None]] = {
        site.site_id: {
            "temperature": None,
            "relative_humidity": None,
            "u_wind": None,
            "v_wind": None,
        }
        for site in PILOT_SITES
    }

    found_coordinates = False
    for dataset in _iter_netcdf_datasets(data):
        for site in PILOT_SITES:
            sampled = _sample_site_meteorology(dataset, site)
            if sampled:
                found_coordinates = True
            for field_name, value in sampled.items():
                if value is not None:
                    merged[site.site_id][field_name] = value

    if not found_coordinates:
        raise SourceOperationError(
            "CAMS NetCDF download did not contain latitude/longitude coordinates",
        )

    rows: list[dict[str, float | str | datetime | None]] = []
    for site in PILOT_SITES:
        values = merged[site.site_id]
        pilot_case = site.site_id.replace("-aq-001", "")
        rows.append(
            {
                "site_id": site.site_id,
                "pilot_case": pilot_case,
                "municipality": site.municipality,
                "longitude": site.longitude,
                "latitude": site.latitude,
                "temperature": values["temperature"],
                "relative_humidity": values["relative_humidity"],
                "wind_speed": _wind_speed(values["u_wind"], values["v_wind"]),
                "observed_at": timestamp,
            },
        )
    return rows


def merge_meteorology_rows(
    left: list[dict[str, float | str | datetime | None]],
    right: list[dict[str, float | str | datetime | None]],
) -> list[dict[str, float | str | datetime | None]]:
    """Merge meteorology field values from two parse batches keyed by site id."""
    merged: dict[str, dict[str, float | str | datetime | None]] = {
        str(row["site_id"]): dict(row) for row in left if row.get("site_id") is not None
    }
    for row in right:
        site_id = row.get("site_id")
        if site_id is None:
            continue
        key = str(site_id)
        existing = merged.get(key)
        if existing is None:
            merged[key] = dict(row)
            continue
        for field_name, value in row.items():
            if value is None:
                continue
            if existing.get(field_name) is None or field_name == "observed_at":
                existing[field_name] = value
    return list(merged.values())
