---
title: "Statistical downscaling"
description: "Neighbourhood air quality from CAMS plus covariates; LabGeo validation."
tags: [ml, downscaling, cams]
order: 130
---

# Statistical downscaling & LabGeo validation

Service 1 (Description §1.8) requires neighbourhood-scale air quality from CAMS plus Sentinel / OSM / topography covariates, validated by LabGeo/ΑΠΘ against EEA stations.

## Status

| Capability | Status |
| --- | --- |
| Neighbourhood grid (~0.01°) per pilot | Implemented (`ml/downscaling/grid.py`) |
| Live covariates (DEM / OSM / Sentinel / land-use) | Implemented (`attach_live_covariates`) — requires PostGIS + rasters |
| Synthetic covariates | Opt-in via `--synthetic` / `make ml.downscaling` for CI |
| Residual Ridge downscaler | Implemented (`ml/downscaling/model.py`) |
| GeoJSON / parquet export | Implemented |
| EEA reference time series | Live: historized `AirQualityObserved` `dataSource=EEA` via `eea_measurements`; synthetic for CI |
| CAMS baseline | Live Timescale/Garage CAMS join; diurnal formula only for `--synthetic` |
| Multi-time apply + temporal pairing | Predictions per reference timestamp; ±3h pairing in `ml/validation/pairing.py` |
| Automated validation report | Implemented (`ml/validation/`) |

## CLI

```bash
# Offline / CI (synthetic covariates + mock EEA references)
python -m ml build-downscaling --synthetic --output .geotwin/data/processed/downscaling
python -m ml validate-eea --synthetic --rebuild
# or
make ml.downscaling
make ml.validate-eea

# Live LabGeo path (requires eea_measurements, dem_openeo, sentinel_openeo, reference_geodata, CAMS)
python -m ml build-downscaling --output .geotwin/data/processed/downscaling
python -m ml validate-eea --rebuild
# or
make ml.downscaling.live
make ml.validate-eea.live
```

Artifacts:

- `.geotwin/data/processed/downscaling/neighbourhood_aq.parquet`
- `.geotwin/data/processed/downscaling/neighbourhood_pm25.geojson`
- `.geotwin/data/processed/downscaling/eea_reference_measurements.parquet`
- `.geotwin/ml/validation-reports/eea_validation_latest.json`

## Method

1. Build a regular grid over Nestos and Sandanski bboxes.
2. Attach neighbourhood covariates from PostGIS OSM/land-use + DEM/Sentinel rasters (or synthetic proxies with `--synthetic`).
3. Train per-pollutant Ridge models on `EEA − CAMS_baseline` residuals at EEA stations.
4. Apply `downscaled = CAMS + residual(features)` on every cell **per reference timestamp**.
5. Validate by pairing each reference measurement to the nearest cell within a time tolerance (±3h); report RMSE/MAE/bias vs CAMS baseline.

## Ingest prerequisites (live)

| Graph | Role |
| --- | --- |
| `eea_stations` / `eea_measurements` | Station POIs + pollutant series → `AirQualityObserved` (`dataSource=EEA`) |
| `cams_air_quality` | Pilot CAMS baselines |
| `dem_openeo` | Copernicus DEM GLO-30 COGs (`indicator=dem`) |
| `sentinel_openeo` | NDVI / NO₂ composites |
| `reference_geodata` | `reference_osm_roads` / `reference_landuse` |

## Next steps

- Optional: publish neighbourhood GeoJSON on the layers map; feed series into LSTM later.
