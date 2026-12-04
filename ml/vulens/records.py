"""Neighbourhood cells in the shape VuLens accepts.

The model keeps columns named ``iXX``, an ``isv`` score, and a geometry.
Only indicators that already exist are renamed into those codes. Missing
sources are reported and left empty.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd

from ml.downscaling.features import FEATURE_COLUMNS
from ml.downscaling.grid import build_neighbourhood_grid
from geotwin_paths import downscaling_dir

# Fixed codes. The saved result keeps the reverse of this map.
COVARIATE_CODES: dict[str, str] = {
    "topo_elevation": "i01",
    "osm_road_density": "i02",
    "sat_ndvi_mean": "i03",
    "sat_no2_mean": "i04",
    "landuse_urban_share": "i05",
}
EUROSTAT_CODES: dict[str, str] = {
    "eurostat_elderly_share": "i06",
    "eurostat_children_share": "i07",
}
FACILITY_CODES: dict[str, str] = {
    "school": "i24a",
    "hospital": "i24b",
    "care_home": "i24c",
}
INDICATOR_LABELS: dict[str, str] = {
    "i01": "elevation",
    "i02": "road density",
    "i03": "vegetation",
    "i04": "nitrogen dioxide",
    "i05": "urban land",
    "i06": "elderly share",
    "i07": "children share",
    "i24a": "far from a school",
    "i24b": "far from a hospital",
    "i24c": "far from a care home",
}

SOURCE_COVARIATES = "downscaling covariates"
SOURCE_EUROSTAT = "Eurostat shares"
SOURCE_FACILITIES = "vulnerability facilities"

_FAR_METRES = 500.0


class VulensInputError(ValueError):
    """Raised when no indicator column can be built."""


@dataclass(frozen=True, slots=True)
class FacilityPoint:
    longitude: float
    latitude: float
    kind: str


@dataclass
class VulensRecords:
    entries: list[dict]
    indicator_labels: dict[str, str]
    missing_sources: list[str] = field(default_factory=list)


def build_vulens_records(
    pilot_cases: tuple[str, ...] = ("nestos", "sandanski"),
    *,
    covariates: pd.DataFrame | None = None,
    eurostat: pd.DataFrame | None = None,
    facilities: list[FacilityPoint] | None = None,
    load_external: bool = False,
) -> VulensRecords:
    """Build one VuLens record per neighbourhood cell.

    ``load_external`` reads the downscaling parquet, the Eurostat sidecar,
    and vulnerability facilities. Tests pass the frames directly instead.
    """
    missing: list[str] = []
    grid = build_neighbourhood_grid(pilot_cases)
    if grid.empty:
        raise VulensInputError("No neighbourhood cells for the selected pilots")

    if load_external:
        covariates, eurostat, facilities, loaded_missing = _load_external(pilot_cases)
        missing.extend(loaded_missing)
    else:
        if covariates is None:
            missing.append(SOURCE_COVARIATES)
        if eurostat is None or eurostat.empty:
            missing.append(SOURCE_EUROSTAT)
        if not facilities:
            missing.append(SOURCE_FACILITIES)

    frame = grid.copy()
    if covariates is not None and not covariates.empty and "cell_id" in covariates.columns:
        present = [column for column in FEATURE_COLUMNS if column in covariates.columns]
        if present:
            reduced = (
                covariates.groupby("cell_id", as_index=False)[present]
                .mean(numeric_only=True)
            )
            frame = frame.merge(reduced, on="cell_id", how="left")
            if not any(frame[column].notna().all() for column in present) and SOURCE_COVARIATES not in missing:
                missing.append(SOURCE_COVARIATES)
        else:
            if SOURCE_COVARIATES not in missing:
                missing.append(SOURCE_COVARIATES)
    elif SOURCE_COVARIATES not in missing and covariates is None:
        missing.append(SOURCE_COVARIATES)

    if eurostat is not None and not eurostat.empty and "pilot_case" in eurostat.columns:
        share_columns = [
            column for column in EUROSTAT_CODES if column in eurostat.columns
        ]
        if share_columns:
            shares = eurostat[["pilot_case", *share_columns]].drop_duplicates("pilot_case")
            frame = frame.merge(shares, on="pilot_case", how="left")
        elif SOURCE_EUROSTAT not in missing:
            missing.append(SOURCE_EUROSTAT)
    elif SOURCE_EUROSTAT not in missing:
        missing.append(SOURCE_EUROSTAT)

    facility_columns = _facility_flags(frame, facilities or [])
    if facility_columns:
        for kind, values in facility_columns.items():
            frame[kind] = values
    elif SOURCE_FACILITIES not in missing:
        missing.append(SOURCE_FACILITIES)

    code_by_source = {**COVARIATE_CODES, **EUROSTAT_CODES, **FACILITY_CODES}
    usable = [
        source
        for source in code_by_source
        if source in frame.columns and frame[source].notna().all()
    ]
    if not usable:
        names = ", ".join(missing) if missing else "no indicator columns"
        raise VulensInputError(f"No indicators available: {names}")

    coded = pd.DataFrame(
        {code_by_source[source]: frame[source].astype(float).to_numpy() for source in usable},
    )
    span = (coded.max() - coded.min()).replace(0, 1.0)
    scaled = (coded - coded.min()) / span
    isv_values = scaled.mean(axis=1).to_numpy()

    labels = {code_by_source[source]: INDICATOR_LABELS[code_by_source[source]] for source in usable}
    entries: list[dict] = []
    for position, (_, row) in enumerate(frame.iterrows()):
        record: dict = {
            "cell_id": str(row["cell_id"]),
            "pilot_case": str(row["pilot_case"]),
            "geometry": _cell_polygon(row),
            "isv": float(isv_values[position]),
        }
        for source in usable:
            record[code_by_source[source]] = float(row[source])
        entries.append(record)

    return VulensRecords(
        entries=entries,
        indicator_labels=labels,
        missing_sources=missing,
    )


def _load_external(
    pilot_cases: tuple[str, ...],
) -> tuple[pd.DataFrame | None, pd.DataFrame | None, list[FacilityPoint], list[str]]:
    missing: list[str] = []
    covariates = _read_covariate_parquet()
    if covariates is None:
        missing.append(SOURCE_COVARIATES)

    eurostat = _read_eurostat(pilot_cases)
    if eurostat is None or eurostat.empty:
        missing.append(SOURCE_EUROSTAT)
        eurostat = None

    try:
        facilities = _read_facilities()
    except Exception:
        facilities = []
    if not facilities:
        missing.append(SOURCE_FACILITIES)
    return covariates, eurostat, facilities, missing


def _read_covariate_parquet() -> pd.DataFrame | None:
    directory = downscaling_dir()
    for name in ("neighbourhood_grid.parquet", "neighbourhood_aq.parquet"):
        path = directory / name
        if not path.is_file():
            continue
        frame = pd.read_parquet(path)
        present = [column for column in FEATURE_COLUMNS if column in frame.columns]
        if present and "cell_id" in frame.columns:
            return frame
    return None


def _read_eurostat(pilot_cases: tuple[str, ...]) -> pd.DataFrame | None:
    from ml.data.config import DatasetBuildConfig
    from ml.data.sources.statistics import load_eurostat_features

    end = datetime.now(UTC)
    config = DatasetBuildConfig(
        start=end - timedelta(days=1),
        end=end,
        output_dir=Path("."),
        pilot_cases=pilot_cases,
    )
    frame, _warnings = load_eurostat_features(config)
    if frame.empty:
        return None
    columns = ["pilot_case", *[column for column in EUROSTAT_CODES if column in frame.columns]]
    if len(columns) == 1:
        return None
    return frame[columns]


def _read_facilities() -> list[FacilityPoint]:
    from ml.data.async_bridge import run_with_session

    async def _query(session):
        from sqlalchemy import select

        from db.models.geospatial_publication import ScorpioLocation

        result = await session.execute(
            select(ScorpioLocation).where(
                ScorpioLocation.entity_type == "PointOfInterest",
                ScorpioLocation.vulnerability_score.is_not(None),
            ),
        )
        points: list[FacilityPoint] = []
        for row in result.scalars().all():
            kind = _facility_kind(row.entity_id, (row.properties or {}).get("name"))
            if kind is None or row.geom is None:
                continue
            from geoalchemy2.shape import to_shape

            geom = to_shape(row.geom)
            points.append(
                FacilityPoint(longitude=float(geom.x), latitude=float(geom.y), kind=kind),
            )
        return points

    return run_with_session(_query)


def _facility_kind(entity_id: str, name: object) -> str | None:
    text = f"{entity_id} {name or ''}".lower().replace("-", " ").replace("_", " ")
    if "care home" in text or "nursing" in text:
        return "care_home"
    if "hospital" in text:
        return "hospital"
    if "school" in text:
        return "school"
    return None


def _facility_flags(
    frame: pd.DataFrame,
    facilities: list[FacilityPoint],
) -> dict[str, list[float]]:
    flags: dict[str, list[float]] = {}
    for kind in FACILITY_CODES:
        places = [point for point in facilities if point.kind == kind]
        if not places:
            continue
        column: list[float] = []
        for row in frame.itertuples(index=False):
            nearest = min(
                _haversine_m(row.longitude, row.latitude, point.longitude, point.latitude)
                for point in places
            )
            column.append(1.0 if nearest > _FAR_METRES else 0.0)
        flags[kind] = column
    return flags


def _haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    import math

    radius = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * radius * math.asin(math.sqrt(a))


def _cell_polygon(row: pd.Series) -> dict:
    west = float(row["west"])
    south = float(row["south"])
    east = float(row["east"])
    north = float(row["north"])
    return {
        "type": "Polygon",
        "coordinates": [[[west, south], [east, south], [east, north], [west, north], [west, south]]],
    }
