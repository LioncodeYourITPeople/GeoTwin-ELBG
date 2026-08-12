"""openEO collection identifiers for Copernicus Data Space."""

# Sentinel-2 L2A surface reflectance
SENTINEL2_L2A = "SENTINEL2_L2A"

# Sentinel-5P L2 atmospheric products (CDSE id is SENTINEL_5P_L2, not SENTINEL_5P)
SENTINEL_5P = "SENTINEL_5P_L2"

# Sentinel-3 SYNERGY aerosol optical depth
SENTINEL3_SYN_AOD = "SENTINEL3_SYN_L2_AOD"

# Sentinel-3 SLSTR land surface temperature
SENTINEL3_SLSTR_LST = "SENTINEL3_SLSTR_L2_LST"

# Band names used in process graphs
S2_BAND_RED = "B04"
S2_BAND_NIR = "B08"
S2_BAND_SCL = "SCL"
# SCL classes kept as clear-sky (snow excluded).
S2_SCL_CLEAR_VALUES: tuple[int, ...] = (4, 5, 6, 7)

S5P_BAND_NO2 = "NO2"
# Prefer Synergy AOD_550; S5P exposes aerosol index bands, not AOD_340nm.
S3_BAND_AOD = "AOD_550"
# Legacy alias kept for callers that still import S5P_BAND_AOD.
S5P_BAND_AOD = S3_BAND_AOD

S3_BAND_LST = "LST"

INDICATOR_NAMES = frozenset({"ndvi", "no2", "aerosol", "lst"})

# Copernicus DEM GLO-30 (orthometric height) on CDSE openEO
COPERNICUS_30 = "COPERNICUS_30"
DEM_BAND = "DEM"
DEM_INDICATOR = "dem"
