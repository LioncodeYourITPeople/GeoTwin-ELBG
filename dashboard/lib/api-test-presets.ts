import type { ApiTestCategory } from "@/lib/api-test-types";
import { ML_JOB_SECTIONS, ML_STATUS_ENDPOINTS } from "@/lib/ml-jobs";

const DEMO_ENTITY = JSON.stringify(
  {
    id: "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:dashboard-test-001",
    type: "AirQualityObserved",
    location: {
      type: "GeoProperty",
      value: {
        type: "Point",
        coordinates: [24.692, 41.129],
      },
    },
    pm25: {
      type: "Property",
      value: 12.5,
      unitCode: "GP",
    },
  },
  null,
  2,
);

const DEMO_SUBSCRIPTION = JSON.stringify(
  {
    type: "Subscription",
    entities: [{ type: "AirQualityObserved" }],
    notification: {
      format: "normalized",
      endpoint: {
        uri: "http://localhost:8000/api/ngsi-ld/notifications",
        accept: "application/json",
      },
    },
  },
  null,
  2,
);

const CAMS_RETRIEVE = JSON.stringify(
  {
    dataset: "cams-global-atmospheric-composition-forecasts",
    variable: ["particulate_matter_2.5um"],
    date: ["2024-06-01"],
    time: ["12:00"],
    type: ["forecast"],
    leadtime_hour: ["0"],
    area: [41.7, 23.0, 41.0, 25.0],
  },
  null,
  2,
);

const OPENEO_JOB = JSON.stringify(
  {
    process_graph: {
      load_collection: {
        process_id: "load_collection",
        arguments: { id: "S2MSI2A" },
      },
    },
    title: "dashboard-test-job",
  },
  null,
  2,
);

export const API_TEST_CATEGORIES: ApiTestCategory[] = [
  {
    id: "account",
    href: "/tests/account",
    title: "Account",
    description: "Authenticated user profile from Keycloak JWT.",
    icon: "user",
    sections: [
      {
        id: "profile",
        title: "Profile",
        actions: [
          {
            id: "me",
            label: "GET /api/me",
            description: "Current user profile and roles",
            method: "GET",
            path: "/api/me",
            minRole: "authenticated",
          },
        ],
      },
    ],
  },
  {
    id: "ngsi-ld",
    href: "/tests/ngsi-ld",
    title: "NGSI-LD broker",
    description: "Scorpio entities, subscriptions, historization, and flow test.",
    icon: "satellite",
    sections: [
      {
        id: "read",
        title: "Read",
        actions: [
          {
            id: "entities",
            label: "List AirQualityObserved",
            method: "GET",
            path: "/api/ngsi-ld/entities?type=AirQualityObserved&limit=5",
            minRole: "authenticated",
          },
          {
            id: "subscriptions",
            label: "List subscriptions",
            method: "GET",
            path: "/api/ngsi-ld/subscriptions?limit=10",
            minRole: "authenticated",
          },
          {
            id: "historization",
            label: "Historization status",
            method: "GET",
            path: "/api/ngsi-ld/historization",
            minRole: "authenticated",
          },
          {
            id: "history",
            label: "Observation history",
            method: "GET",
            path: "/api/ngsi-ld/history?limit=5&entity_type=AirQualityObserved",
            minRole: "authenticated",
          },
        ],
      },
      {
        id: "write",
        title: "Write (operator+)",
        actions: [
          {
            id: "seed",
            label: "Seed demo entities",
            method: "POST",
            path: "/api/ngsi-ld/seed",
            minRole: "operator",
          },
          {
            id: "geotwin-subs",
            label: "Register GeoTwin subscriptions",
            method: "POST",
            path: "/api/ngsi-ld/subscriptions/geotwin",
            minRole: "operator",
          },
          {
            id: "upsert",
            label: "Upsert test entity",
            method: "POST",
            path: "/api/ngsi-ld/entities/upsert",
            body: DEMO_ENTITY,
            minRole: "operator",
          },
          {
            id: "create-sub",
            label: "Create subscription",
            method: "POST",
            path: "/api/ngsi-ld/subscriptions",
            body: DEMO_SUBSCRIPTION,
            minRole: "operator",
          },
          {
            id: "flow-test",
            label: "Run end-to-end flow test",
            method: "POST",
            path: "/api/ngsi-ld/flow-test",
            minRole: "operator",
            slow: true,
          },
        ],
      },
      {
        id: "admin",
        title: "Admin",
        actions: [
          {
            id: "delete-entity",
            label: "Delete test entity",
            method: "DELETE",
            path: "/api/ngsi-ld/entities/urn:ngsi-ld:AirQualityObserved:GeoTwin:local:dashboard-test-001",
            minRole: "admin",
            destructive: true,
          },
        ],
      },
    ],
  },
  {
    id: "files",
    href: "/tests/files",
    title: "Garage files",
    description: "S3-compatible object storage upload, download, and metadata.",
    icon: "folder",
    sections: [
      {
        id: "objects",
        title: "Objects",
        actions: [
          {
            id: "upload",
            label: "Upload dashboard-test.txt",
            method: "PUT",
            path: "/api/files/dashboard-test.txt",
            body: "GeoTwin dashboard API test object",
            contentType: "text/plain",
            minRole: "operator",
          },
          {
            id: "head",
            label: "HEAD dashboard-test.txt",
            method: "HEAD",
            path: "/api/files/dashboard-test.txt",
            minRole: "authenticated",
          },
          {
            id: "download",
            label: "GET dashboard-test.txt",
            method: "GET",
            path: "/api/files/dashboard-test.txt",
            minRole: "authenticated",
          },
          {
            id: "delete",
            label: "DELETE dashboard-test.txt",
            method: "DELETE",
            path: "/api/files/dashboard-test.txt",
            minRole: "admin",
            destructive: true,
          },
        ],
      },
    ],
  },
  {
    id: "pipelines",
    href: "/tests/pipelines",
    title: "Ingestion pipelines",
    description: "Bonobo ETL graphs (admin only, may run for several minutes).",
    icon: "workflow",
    sections: [
      {
        id: "graphs",
        title: "Graphs",
        actions: [
          {
            id: "list",
            label: "List pipeline graphs",
            method: "GET",
            path: "/api/pipelines",
            minRole: "admin",
          },
          {
            id: "run-cams-aq",
            label: "Run cams_air_quality",
            method: "POST",
            path: "/api/pipelines/cams_air_quality",
            minRole: "admin",
            slow: true,
          },
          {
            id: "run-cams-weather",
            label: "Run cams_weather",
            method: "POST",
            path: "/api/pipelines/cams_weather",
            minRole: "admin",
            slow: true,
          },
        ],
      },
    ],
  },
  {
    id: "sources",
    href: "/tests/sources",
    title: "External sources",
    description: "Proxied upstream APIs: CAMS, EEA, Eurostat, OSM, Copernicus, openEO.",
    icon: "database",
    sections: [
      {
        id: "catalog",
        title: "Catalog",
        actions: [
          {
            id: "list",
            label: "List external sources",
            method: "GET",
            path: "/api/sources",
            minRole: "authenticated",
          },
          {
            id: "registry",
            label: "Full source registry",
            method: "GET",
            path: "/api/sources/registry",
            minRole: "authenticated",
          },
          {
            id: "cams-health",
            label: "CAMS health",
            method: "GET",
            path: "/api/sources/cams/health",
            minRole: "authenticated",
          },
        ],
      },
      {
        id: "cams",
        title: "CAMS",
        actions: [
          {
            id: "datasets",
            label: "List datasets",
            method: "GET",
            path: "/api/sources/cams/datasets",
            minRole: "authenticated",
          },
          {
            id: "retrieve",
            label: "Submit retrieve job",
            method: "POST",
            path: "/api/sources/cams/retrieve",
            body: CAMS_RETRIEVE,
            minRole: "operator",
            slow: true,
          },
        ],
      },
      {
        id: "eea",
        title: "EEA",
        actions: [
          {
            id: "stations",
            label: "Air quality stations (GR/BG)",
            method: "GET",
            path: "/api/sources/eea/stations?limit=10",
            minRole: "authenticated",
          },
        ],
      },
      {
        id: "eurostat",
        title: "Eurostat",
        actions: [
          {
            id: "search",
            label: "Search datasets (gdp)",
            method: "GET",
            path: "/api/sources/eurostat/datasets/search?q=gdp&limit=5",
            minRole: "authenticated",
          },
          {
            id: "dataset",
            label: "Fetch demo_r_pjangrp3",
            method: "GET",
            path: "/api/sources/eurostat/datasets/demo_r_pjangrp3",
            minRole: "authenticated",
          },
        ],
      },
      {
        id: "osm",
        title: "OpenStreetMap",
        actions: [
          {
            id: "geocode",
            label: "Geocode Nestos",
            method: "GET",
            path: "/api/sources/osm/geocode?q=Nestos%20Greece&limit=3",
            minRole: "authenticated",
          },
          {
            id: "roads",
            label: "Roads in pilot bbox",
            method: "GET",
            path: "/api/sources/osm/roads",
            minRole: "authenticated",
            slow: true,
          },
        ],
      },
      {
        id: "copernicus",
        title: "Copernicus STAC",
        actions: [
          {
            id: "s2",
            label: "Sentinel-2 search (Nestos)",
            method: "GET",
            path: "/api/sources/copernicus/sentinel-2/search?west=24.55&south=41.05&east=24.85&north=41.25&start=2024-06-01T00:00:00Z&end=2024-06-30T23:59:59Z&limit=5",
            minRole: "authenticated",
          },
          {
            id: "s5p",
            label: "Sentinel-5P search (Nestos)",
            method: "GET",
            path: "/api/sources/copernicus/sentinel-5p/search?west=24.55&south=41.05&east=24.85&north=41.25&start=2024-06-01T00:00:00Z&end=2024-06-30T23:59:59Z&limit=5",
            minRole: "authenticated",
          },
        ],
      },
      {
        id: "openeo",
        title: "openEO",
        actions: [
          {
            id: "collections",
            label: "List collections",
            method: "GET",
            path: "/api/sources/openeo/collections",
            minRole: "authenticated",
          },
          {
            id: "job",
            label: "Create batch job",
            method: "POST",
            path: "/api/sources/openeo/jobs",
            body: OPENEO_JOB,
            minRole: "operator",
            slow: true,
          },
        ],
      },
    ],
  },
  {
    id: "ml",
    href: "/tests/ml",
    title: "Machine learning",
    description:
      "Dataset build, LSTM forecasting, and Random Forest health risk scoring.",
    icon: "brain",
    sections: [
      {
        id: "status",
        title: "Artifact status",
        actions: ML_STATUS_ENDPOINTS.map((endpoint) => ({
          id: `ml-status-${endpoint.id}`,
          label: `GET ${endpoint.label} status`,
          method: "GET" as const,
          path: endpoint.path,
          minRole: "authenticated" as const,
        })),
      },
      ...ML_JOB_SECTIONS.map((section) => ({
        id: section.id,
        title: section.title,
        description: section.description,
        actions: section.actions.map((action) => ({
          id: action.id,
          label: action.label,
          description: action.description,
          method: action.method,
          path: action.path,
          body: action.body,
          minRole: action.minRole,
          slow: action.slow,
        })),
      })),
    ],
  },
  {
    id: "platform",
    href: "/tests/platform",
    title: "Platform integrations",
    description: "Open data catalog and EDC connector connectivity.",
    icon: "layers",
    sections: [
      {
        id: "status",
        title: "Status",
        actions: [
          {
            id: "platform-status",
            label: "GET /api/platform/status",
            method: "GET",
            path: "/api/platform/status",
            minRole: "authenticated",
          },
        ],
      },
    ],
  },
];

export function getApiTestCategory(id: string): ApiTestCategory | undefined {
  return API_TEST_CATEGORIES.find((category) => category.id === id);
}
