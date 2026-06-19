"""FIWARE Smart Data Model context URLs and entity type constants."""

FIWARE_ENVIRONMENT_CONTEXT = (
    "https://raw.githubusercontent.com/smartdatamodels/dataModel.Environment/"
    "master/context.jsonld"
)
FIWARE_POINT_OF_INTEREST_CONTEXT = (
    "https://raw.githubusercontent.com/smartdatamodels/dataModel.PointOfInterest/"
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
