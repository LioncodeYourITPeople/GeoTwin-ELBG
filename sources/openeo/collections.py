"""openEO collection identifiers for Copernicus Data Space."""

# Sentinel-2 L2A surface reflectance
SENTINEL2_L2A = "SENTINEL2_L2A"

# Sentinel-5P L2 atmospheric products
SENTINEL_5P = "SENTINEL_5P"

# Sentinel-3 SLSTR land surface temperature
SENTINEL3_SLSTR_LST = "SENTINEL3_SLSTR_L2_LST"

# Band names used in process graphs
S2_BAND_RED = "B04"
S2_BAND_NIR = "B08"
S2_BAND_SCL = "SCL"

S5P_BAND_NO2 = "NO2"
S5P_BAND_AOD = "AOD_340nm"

S3_BAND_LST = "LST"

INDICATOR_NAMES = frozenset({"ndvi", "no2", "aerosol", "lst"})
