"""FIWARE Smart Data Model context URLs and entity type constants."""

from typing import Any, Literal

FIWARE_DATA_MODEL = "https://uri.fiware.org/ns/dataModel#"
# Official Smart Data Models @context expands attributes to these namespaces
# (Scorpio notifications often arrive already expanded).
SMART_DATA_MODELS = "https://smartdatamodels.org/"
SMART_DATA_MODELS_ENVIRONMENT = f"{SMART_DATA_MODELS}dataModel.Environment/"
SMART_DATA_MODELS_POINT_OF_INTEREST = f"{SMART_DATA_MODELS}dataModel.PointOfInterest/"
FIWARE_ENVIRONMENT_CONTEXT = (
    "https://raw.githubusercontent.com/smart-data-models/dataModel.Environment/"
    "master/context.jsonld"
)
FIWARE_POINT_OF_INTEREST_CONTEXT = (
    "https://raw.githubusercontent.com/smart-data-models/dataModel.PointOfInterest/"
    "master/context.jsonld"
)
ETSI_DEFAULT_CONTEXT = "https://uri.etsi.org/ngsi-ld/default-context.jsonld"

ENTITY_TYPE_AIR_QUALITY = "AirQualityObserved"
ENTITY_TYPE_WEATHER = "WeatherObserved"
ENTITY_TYPE_POINT_OF_INTEREST = "PointOfInterest"

GEOTWIN_ENTITY_TYPES = (
    ENTITY_TYPE_AIR_QUALITY,
    ENTITY_TYPE_WEATHER,
    ENTITY_TYPE_POINT_OF_INTEREST,
)

CONTEXT_BY_ENTITY_TYPE: dict[str, str] = {
    ENTITY_TYPE_AIR_QUALITY: FIWARE_ENVIRONMENT_CONTEXT,
    ENTITY_TYPE_WEATHER: FIWARE_ENVIRONMENT_CONTEXT,
    ENTITY_TYPE_POINT_OF_INTEREST: FIWARE_POINT_OF_INTEREST_CONTEXT,
}

# Scorpio cannot always fetch remote @context URLs in local dev — use inline context.
INLINE_NGSI_LD_CONTEXT: dict[str, str] = {
    "Property": "https://uri.etsi.org/ngsi-ld/Property",
    "GeoProperty": "https://uri.etsi.org/ngsi-ld/GeoProperty",
    "DateTime": "https://uri.etsi.org/ngsi-ld/DateTime",
    "unitCode": "https://uri.etsi.org/ngsi-ld/unitCode",
    "Subscription": "https://uri.etsi.org/ngsi-ld/Subscription",
    "Relationship": "https://uri.etsi.org/ngsi-ld/Relationship",
}

# Compact term → preferred URI for outbound @context / term maps.
FIWARE_ATTRIBUTE_TERMS: dict[str, dict[str, str]] = {
    ENTITY_TYPE_AIR_QUALITY: {
        "location": f"{FIWARE_DATA_MODEL}location",
        "dateObserved": f"{FIWARE_DATA_MODEL}dateObserved",
        "pm25": f"{FIWARE_DATA_MODEL}pm25",
        "pm10": f"{FIWARE_DATA_MODEL}pm10",
        "no2": f"{FIWARE_DATA_MODEL}no2",
        "o3": f"{FIWARE_DATA_MODEL}o3",
        "so2": f"{FIWARE_DATA_MODEL}so2",
        "airQualityIndex": f"{FIWARE_DATA_MODEL}airQualityIndex",
    },
    ENTITY_TYPE_WEATHER: {
        "location": f"{FIWARE_DATA_MODEL}location",
        "dateObserved": f"{FIWARE_DATA_MODEL}dateObserved",
        "temperature": f"{FIWARE_DATA_MODEL}temperature",
        "relativeHumidity": f"{FIWARE_DATA_MODEL}relativeHumidity",
        "windSpeed": f"{FIWARE_DATA_MODEL}windSpeed",
    },
    ENTITY_TYPE_POINT_OF_INTEREST: {
        "location": f"{FIWARE_DATA_MODEL}location",
        "name": f"{FIWARE_DATA_MODEL}name",
        "category": f"{FIWARE_DATA_MODEL}category",
    },
}

# Extra expanded URIs Scorpio may emit (official SDM context) → same compact names.
ATTRIBUTE_URI_ALIASES: dict[str, dict[str, tuple[str, ...]]] = {
    ENTITY_TYPE_AIR_QUALITY: {
        "location": (f"{SMART_DATA_MODELS}location",),
        "dateObserved": (f"{SMART_DATA_MODELS}dateObserved",),
        "pm25": (f"{SMART_DATA_MODELS_ENVIRONMENT}pm25",),
        "pm10": (f"{SMART_DATA_MODELS_ENVIRONMENT}pm10",),
        "no2": (f"{SMART_DATA_MODELS_ENVIRONMENT}no2",),
        "o3": (f"{SMART_DATA_MODELS_ENVIRONMENT}o3",),
        "so2": (f"{SMART_DATA_MODELS_ENVIRONMENT}so2",),
        "airQualityIndex": (f"{SMART_DATA_MODELS_ENVIRONMENT}airQualityIndex",),
    },
    ENTITY_TYPE_WEATHER: {
        "location": (f"{SMART_DATA_MODELS}location",),
        "dateObserved": (f"{SMART_DATA_MODELS}dateObserved",),
        "temperature": (f"{SMART_DATA_MODELS_ENVIRONMENT}temperature",),
        "relativeHumidity": (f"{SMART_DATA_MODELS_ENVIRONMENT}relativeHumidity",),
        "windSpeed": (f"{SMART_DATA_MODELS_ENVIRONMENT}windSpeed",),
    },
    ENTITY_TYPE_POINT_OF_INTEREST: {
        "location": (f"{SMART_DATA_MODELS}location",),
        "name": (f"{SMART_DATA_MODELS_POINT_OF_INTEREST}name", f"{SMART_DATA_MODELS}name"),
        "category": (
            f"{SMART_DATA_MODELS_POINT_OF_INTEREST}category",
            f"{SMART_DATA_MODELS}category",
        ),
    },
}

ModelStatus = Literal["core", "deferred"]

GEOTWIN_SUPPORTED_MODELS: list[dict[str, Any]] = [
    {
        "type": ENTITY_TYPE_AIR_QUALITY,
        "status": "core",
        "spec_url": (
            "https://github.com/smart-data-models/dataModel.Environment/"
            "tree/master/AirQualityObserved"
        ),
        "context_url": FIWARE_ENVIRONMENT_CONTEXT,
        "use_cases": [
            "CAMS atmospheric observations",
            "EEA validation",
            "LSTM 48-72h pollution forecasts",
        ],
    },
    {
        "type": ENTITY_TYPE_WEATHER,
        "status": "core",
        "spec_url": (
            "https://github.com/smart-data-models/dataModel.Environment/"
            "tree/master/WeatherObserved"
        ),
        "context_url": FIWARE_ENVIRONMENT_CONTEXT,
        "use_cases": [
            "CAMS meteorology covariates",
            "Downscaling inputs",
            "Policy scenario analysis",
        ],
    },
    {
        "type": ENTITY_TYPE_POINT_OF_INTEREST,
        "status": "core",
        "spec_url": (
            "https://github.com/smart-data-models/dataModel.PointOfInterest/"
            "tree/master/PointOfInterest"
        ),
        "context_url": FIWARE_POINT_OF_INTEREST_CONTEXT,
        "use_cases": [
            "Vulnerability facilities (schools, hospitals, care homes)",
            "Random Forest risk scores",
        ],
    },
    {
        "type": "WaterLevelObserved",
        "status": "deferred",
        "spec_url": (
            "https://github.com/smart-data-models/dataModel.Environment/"
            "tree/master/WaterLevelObserved"
        ),
        "context_url": FIWARE_ENVIRONMENT_CONTEXT,
        "use_cases": [
            "Nestos e-Nestos river water-level sensors (Phase 2 supplementary IoT)",
        ],
    },
]
