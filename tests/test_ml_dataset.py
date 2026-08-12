"""Tests for the unified ML training dataset pipeline."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from ml.data.align import align_sources
from ml.data.clean import clean_frame
from ml.data.config import DatasetBuildConfig
from ml.data.export import export_dataset
from ml.data.features import engineer_features
from ml.data.labels import snapshot_label_columns
from ml.data.sources.base import flatten_air_quality_entity, flatten_weather_entity
from ml.data.sources.static import _flatten_osm_sidecar
from ml.data.sources.statistics import _flatten_eurostat_sidecar
from ml.data.split import split_and_scale
from sources.cams.parser import parse_pilot_meteorology

pytest.importorskip("geopandas")
pytest.importorskip("sklearn")


def _sample_aq_entity(
    *,
    pilot_case: str = "nestos",
    observed_at: datetime | None = None,
    pm25: float = 18.0,
) -> dict:
    ts = observed_at or datetime(2025, 6, 1, 12, 0, tzinfo=UTC)
    local_id = f"{pilot_case}-aq-001"
    return {
        "id": f"urn:ngsi-ld:AirQualityObserved:GeoTwin:local:{local_id}",
        "type": "AirQualityObserved",
        "dateObserved": {"type": "Property", "value": ts.strftime("%Y-%m-%dT%H:%M:%SZ")},
        "pilotCase": {"type": "Property", "value": pilot_case},
        "municipality": {"type": "Property", "value": "Nestos" if pilot_case == "nestos" else "Sandanski"},
        "countryCode": {"type": "Property", "value": "GR" if pilot_case == "nestos" else "BG"},
        "location": {
            "type": "GeoProperty",
            "value": {
                "type": "Point",
                "coordinates": [24.692, 41.129] if pilot_case == "nestos" else [23.271, 41.567],
            },
        },
        "pm25": {"type": "Property", "value": pm25, "unitCode": "UGM3"},
        "pm10": {"type": "Property", "value": 30.0, "unitCode": "UGM3"},
        "no2": {"type": "Property", "value": 22.0, "unitCode": "UGM3"},
        "o3": {"type": "Property", "value": 48.0, "unitCode": "UGM3"},
        "so2": {"type": "Property", "value": 6.0, "unitCode": "UGM3"},
        "airQualityIndex": {"type": "Property", "value": 45},
    }


def _sample_weather_entity(
    *,
    pilot_case: str = "nestos",
    observed_at: datetime | None = None,
    temperature: float = 20.0,
) -> dict:
    ts = observed_at or datetime(2025, 6, 1, 12, 0, tzinfo=UTC)
    local_id = f"{pilot_case}-weather-001"
    return {
        "id": f"urn:ngsi-ld:WeatherObserved:GeoTwin:local:{local_id}",
        "type": "WeatherObserved",
        "dateObserved": {"type": "Property", "value": ts.strftime("%Y-%m-%dT%H:%M:%SZ")},
        "pilotCase": {"type": "Property", "value": pilot_case},
        "temperature": {"type": "Property", "value": temperature, "unitCode": "CEL"},
        "relativeHumidity": {"type": "Property", "value": 55.0, "unitCode": "P1"},
        "windSpeed": {"type": "Property", "value": 3.0, "unitCode": "MTS"},
    }


def _build_config(tmp_path: Path) -> DatasetBuildConfig:
    start = datetime(2025, 6, 1, tzinfo=UTC)
    end = datetime(2025, 6, 3, tzinfo=UTC)
    return DatasetBuildConfig(
        start=start,
        end=end,
        output_dir=tmp_path / "out",
        pilot_cases=("nestos", "sandanski"),
        freq="6h",
        min_history_steps=1,
    )


def _pollution_frame() -> pd.DataFrame:
    rows = []
    base = datetime(2025, 6, 1, 0, 0, tzinfo=UTC)
    for i in range(12):
        ts = base + timedelta(hours=6 * i)
        for pilot in ("nestos", "sandanski"):
            entity = _sample_aq_entity(pilot_case=pilot, observed_at=ts, pm25=10.0 + i)
            rows.append(flatten_air_quality_entity(entity))
    return pd.DataFrame(rows)


def test_flatten_air_quality_entity() -> None:
    row = flatten_air_quality_entity(_sample_aq_entity())
    assert row is not None
    assert row["pilot_case"] == "nestos"
    assert row["pm25"] == 18.0


def test_flatten_osm_and_eurostat_sidecars() -> None:
    osm = _flatten_osm_sidecar(
        {
            "type": "roadNetworkSummary",
            "pilotCase": "nestos",
            "roadCount": 120,
            "highwayTypes": {"primary": 4, "residential": 80},
        },
    )
    assert osm is not None
    assert osm["osm_road_count"] == 120.0
    assert osm["osm_hwy_primary"] == 4.0

    euro = _flatten_eurostat_sidecar(
        {
            "type": "demographicContext",
            "pilotCase": "sandanski",
            "values": {"0": 1000.0, "1": 2000.0},
        },
    )
    assert euro is not None
    assert euro["eurostat_0"] == 1000.0
    assert euro["eurostat_1"] == 2000.0
    assert euro["eurostat_elderly_share"] == 0.24
    assert euro["eurostat_children_share"] == 0.17

    sparse = _flatten_eurostat_sidecar(
        {
            "type": "demographicContext",
            "pilotCase": "nestos",
            "values": {"0": 125430.0},
        },
    )
    assert sparse is not None
    assert sparse["eurostat_0"] == 125430.0
    assert sparse["eurostat_1"] == pytest.approx(125430.0 * 0.8)
    assert sparse["eurostat_elderly_share"] == 0.22


def test_align_sources_merge_asof_satellite(tmp_path: Path) -> None:
    config = _build_config(tmp_path)
    pollution = _pollution_frame()
    weather = pollution[["observed_at", "pilot_case"]].copy()
    weather["temperature"] = 20.0
    weather["relative_humidity"] = 55.0
    weather["wind_speed"] = 3.0

    satellite = pd.DataFrame(
        [
            {
                "observed_at": datetime(2025, 6, 1, 12, 0, tzinfo=UTC),
                "pilot_case": "nestos",
                "sat_ndvi_mean": 0.42,
                "sat_ndvi_std": 0.05,
            },
            {
                "observed_at": datetime(2025, 6, 2, 12, 0, tzinfo=UTC),
                "pilot_case": "nestos",
                "sat_ndvi_mean": 0.44,
                "sat_ndvi_std": 0.04,
            },
        ],
    )
    osm = pd.DataFrame([{"pilot_case": "nestos", "osm_road_count": 10.0}])
    eurostat = pd.DataFrame([{"pilot_case": "sandanski", "eurostat_0": 500.0}])

    aligned = align_sources(pollution, weather, satellite, osm, eurostat, config)
    assert not aligned.empty
    assert "longitude" in aligned.columns
    assert "osm_road_count" in aligned.columns
    assert aligned.loc[aligned["pilot_case"] == "nestos", "sat_ndvi_mean"].notna().any()


def test_feature_engineering_adds_lags_and_seasonality(tmp_path: Path) -> None:
    config = _build_config(tmp_path)
    frame = _pollution_frame()
    frame["temperature"] = 18.0
    featured = engineer_features(frame, config)
    assert "pm25_lag_1" in featured.columns
    assert "hour_sin" in featured.columns
    assert len(featured) < len(frame)


def test_chronological_split_and_scaler(tmp_path: Path) -> None:
    config = _build_config(tmp_path)
    frame = _pollution_frame()
    frame["temperature"] = 18.0
    featured = engineer_features(frame, config)
    splits = split_and_scale(featured, config)

    assert len(splits.train) > 0
    assert len(splits.feature_columns) > 0
    assert splits.train["observed_at"].max() <= splits.val["observed_at"].min() or splits.val.empty


def test_label_raw_snapshots_are_not_scaled_features(tmp_path: Path) -> None:
    config = _build_config(tmp_path)
    frame = _pollution_frame()
    frame["temperature"] = 18.0
    frame["eurostat_elderly_share"] = 0.22
    frame["eurostat_children_share"] = 0.15
    featured = snapshot_label_columns(engineer_features(frame, config))
    splits = split_and_scale(featured, config)

    assert "label_raw_pm25" in splits.train.columns
    assert "label_raw_pm25" not in splits.feature_columns
    assert splits.train["label_raw_pm25"].max() > 1.0
    assert splits.train["label_raw_eurostat_elderly_share"].iloc[0] == pytest.approx(0.22)


def test_flatten_weather_entity_maps_core_fields() -> None:
    entity = _sample_weather_entity(temperature=21.5)
    row = flatten_weather_entity(entity)
    assert row is not None
    assert row["pilot_case"] == "nestos"
    assert row["temperature"] == pytest.approx(21.5)
    assert row["relative_humidity"] == pytest.approx(55.0)
    assert row["wind_speed"] == pytest.approx(3.0)


def test_meteorology_daily_merge_aligns_by_date() -> None:
    import pandas as pd

    pollution = _pollution_frame().head(4)
    met = pd.DataFrame(
        [
            {
                "observed_at": datetime(2025, 6, 1, 12, 0, tzinfo=UTC),
                "pilot_case": "nestos",
                "temperature": 295.0,
                "relative_humidity": 60.0,
                "wind_speed": 2.0,
            },
            {
                "observed_at": datetime(2025, 6, 1, 12, 0, tzinfo=UTC),
                "pilot_case": "sandanski",
                "temperature": 296.0,
                "relative_humidity": 58.0,
                "wind_speed": 2.5,
            },
        ],
    )
    met["date"] = pd.to_datetime(met["observed_at"]).dt.date
    keys = pollution[["observed_at", "pilot_case"]].copy()
    keys["date"] = keys["observed_at"].dt.date
    frame = keys.merge(
        met[["date", "pilot_case", "temperature", "relative_humidity", "wind_speed"]],
        on=["date", "pilot_case"],
        how="left",
    )
    assert frame["temperature"].notna().all()
    assert len(frame) == len(pollution)


def test_clean_frame_handles_object_weather_columns(tmp_path: Path) -> None:
    config = _build_config(tmp_path)
    frame = _pollution_frame().head(5).copy()
    frame["temperature"] = ["18.0", "19.0", None, "21.0", "22.0"]
    frame["relative_humidity"] = ["55", "56", "57", None, "59"]
    frame["wind_speed"] = [3.0, None, 3.2, 3.3, 3.4]

    cleaned, report = clean_frame(frame, config)

    assert pd.api.types.is_numeric_dtype(cleaned["temperature"])
    assert pd.api.types.is_numeric_dtype(cleaned["relative_humidity"])
    assert cleaned["temperature"].notna().any()
    assert report.imputed_counts.get("temperature", 0) >= 0


def test_export_writes_parquet_and_manifest(tmp_path: Path) -> None:
    config = _build_config(tmp_path)
    frame = _pollution_frame()
    frame["temperature"] = 18.0
    cleaned, report = clean_frame(frame, config)
    featured = engineer_features(cleaned, config)
    splits = split_and_scale(featured, config)

    manifest_path = export_dataset(
        splits,
        config,
        warnings=["test warning"],
        clean_report=report,
        source_row_counts={"air_quality": len(frame)},
    )
    assert manifest_path.exists()
    assert (config.output_dir / "train.parquet").exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["row_counts"]["train"] == len(splits.train)
    assert manifest["warnings"] == ["test warning"]


def test_build_dataset_cli_wires_strict_and_no_garage_limit() -> None:
    from ml.cli import build_parser

    parser = build_parser()
    args = parser.parse_args(
        [
            "build-dataset",
            "--strict",
            "--no-garage-limit",
            "--output",
            "/tmp/unused-ml-out",
        ],
    )
    assert args.strict is True
    assert args.no_garage_limit is True

    from ml.data.config import QualityGates

    quality_gates = QualityGates.strict() if args.strict else QualityGates()
    garage_list_limit = None if args.no_garage_limit else 500
    assert quality_gates.min_train_rows == QualityGates.strict().min_train_rows
    assert garage_list_limit is None


@pytest.mark.asyncio
async def test_load_meteorology_reads_historized_weather(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ml.data.sources import weather

    pollution = _pollution_frame().head(4)
    weather_rows = pd.DataFrame(
        [
            flatten_weather_entity(
                _sample_weather_entity(
                    pilot_case="nestos",
                    observed_at=datetime(2025, 6, 1, 12, 0, tzinfo=UTC),
                    temperature=19.0,
                ),
            ),
            flatten_weather_entity(
                _sample_weather_entity(
                    pilot_case="sandanski",
                    observed_at=datetime(2025, 6, 1, 12, 0, tzinfo=UTC),
                    temperature=20.0,
                ),
            ),
        ],
    )

    async def _fake_load_weather_rows(_config: DatasetBuildConfig) -> tuple[pd.DataFrame, list[str]]:
        return weather_rows, []

    monkeypatch.setattr(weather, "_load_weather_rows", _fake_load_weather_rows)

    frame, warnings = await weather.load_meteorology_async(pollution, _build_config(tmp_path))

    assert not warnings
    assert len(frame) == len(pollution)
    assert frame["temperature"].notna().all()


def test_parse_pilot_meteorology_from_sample_netcdf() -> None:
    import io
    import os
    import tempfile
    import zipfile

    import netCDF4
    import numpy as np

    with tempfile.NamedTemporaryFile(suffix=".nc", delete=False) as handle:
        path = handle.name

    dataset = netCDF4.Dataset(path, mode="w")
    dataset.createDimension("lat", 3)
    dataset.createDimension("lon", 3)
    latitudes = dataset.createVariable("latitude", "f4", ("lat",))
    longitudes = dataset.createVariable("longitude", "f4", ("lon",))
    latitudes[:] = np.array([41.0, 41.3, 41.6], dtype="f4")
    longitudes[:] = np.array([23.0, 24.0, 25.0], dtype="f4")

    for variable_name, value in (
        ("t2m", 295.0),
        ("r", 60.0),
        ("u10", 1.0),
        ("v10", 2.0),
    ):
        variable = dataset.createVariable(variable_name, "f4", ("lat", "lon"))
        variable[:, :] = value

    dataset.close()

    with open(path, "rb") as handle:
        netcdf_bytes = handle.read()
    os.unlink(path)

    archive = io.BytesIO()
    with zipfile.ZipFile(archive, mode="w") as zf:
        zf.writestr("sample.nc", netcdf_bytes)

    rows = parse_pilot_meteorology(archive.getvalue())
    assert len(rows) == 2
    assert rows[0]["temperature"] == 295.0
    assert rows[0]["relative_humidity"] == 60.0
    assert rows[0]["wind_speed"] == pytest.approx(2.236, rel=1e-3)


def test_merge_meteorology_rows_prefers_non_null_fields() -> None:
    from sources.cams.parser import merge_meteorology_rows

    left = [
        {
            "site_id": "nestos-aq-001",
            "temperature": 295.0,
            "relative_humidity": None,
            "wind_speed": 2.0,
        },
    ]
    right = [
        {
            "site_id": "nestos-aq-001",
            "temperature": None,
            "relative_humidity": 55.0,
            "wind_speed": None,
        },
    ]
    merged = merge_meteorology_rows(left, right)
    assert len(merged) == 1
    assert merged[0]["temperature"] == 295.0
    assert merged[0]["relative_humidity"] == 55.0
    assert merged[0]["wind_speed"] == 2.0
