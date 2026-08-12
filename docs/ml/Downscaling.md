# Statistical downscaling & LabGeo validation

Service 1 (Description §1.8) requires neighbourhood-scale air quality from CAMS plus Sentinel / OSM / topography covariates, validated by LabGeo/ΑΠΘ against EEA stations.

## Status

| Capability | Status |
| --- | --- |
| Neighbourhood grid (~0.01°) per pilot | Implemented (`ml/downscaling/grid.py`) |
| Covariate scaffold (DEM / OSM / Sentinel proxies) | Synthetic spatial fields until live rasters |
| Residual Ridge downscaler | Implemented (`ml/downscaling/model.py`) |
| GeoJSON / parquet export | Implemented |
| EEA reference time series (live API) | Scaffold uses synthetic measurements aligned to mock EEA stations |
| Automated validation report | Implemented (`ml/validation/`) |

## CLI

```bash
# Offline / CI (synthetic covariates + mock EEA references)
python -m ml build-downscaling --synthetic --output .geotwin/data/processed/downscaling
python -m ml validate-eea --synthetic --rebuild
# or
make ml.downscaling
make ml.validate-eea

# Live path (requires real EEA ingest + covariates — not yet wired)
python -m ml build-downscaling --output .geotwin/data/processed/downscaling
```

Artifacts:

- `.geotwin/data/processed/downscaling/neighbourhood_aq.parquet`
- `.geotwin/data/processed/downscaling/neighbourhood_pm25.geojson`
- `.geotwin/data/processed/downscaling/eea_reference_measurements.parquet`
- `.geotwin/ml/validation-reports/eea_validation_latest.json`

## Method

1. Build a regular grid over Nestos and Sandanski bboxes.
2. Attach neighbourhood covariates (currently deterministic proxies for elevation, road density, NDVI, satellite NO₂, urban land-use share).
3. Train per-pollutant Ridge models on `EEA − CAMS_baseline` residuals at mock EEA stations.
4. Apply `downscaled = CAMS_baseline + residual(features)` on every cell.
5. Validate by pairing each reference measurement to the nearest cell; report RMSE/MAE/bias vs CAMS baseline.

## Next steps (LabGeo / production)

- Ingest live EEA pollutant time series (`dataSource=EEA`) instead of synthetic references.
- Replace synthetic covariates with DEM COGs, PostGIS `reference_landuse`, and per-cell OSM density.
- Optional: publish neighbourhood GeoJSON on the layers map; feed series into LSTM later.
