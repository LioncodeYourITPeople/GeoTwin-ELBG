import "server-only";

import { getKeycloakConfig } from "@/lib/keycloak";
import type { PlatformHealth, ServiceCheck, ServiceStatus } from "@/lib/health-types";

export type { PlatformHealth, ServiceCheck, ServiceStatus } from "@/lib/health-types";

type BackendHealthResponse = {
  status?: string;
  database?: string;
  garage?: string;
  scorpio?: string;
  catalog?: string;
  geoserver?: string;
  edc?: string;
  sources?: BackendSourceHealth[];
};

type BackendSourceHealth = {
  source_id: string;
  configured: boolean;
  reachable?: boolean | null;
  detail?: string | null;
  name?: string;
  url?: string;
  description?: string;
};

const SOURCE_FALLBACKS: Record<
  string,
  { name: string; description: string; url: string }
> = {
  cams: {
    name: "Copernicus CAMS",
    description: "Atmospheric composition forecasts and analyses (ADS API).",
    url: "https://atmosphere.copernicus.eu",
  },
  eea: {
    name: "EEA",
    description: "European Environment Agency reference air-quality data.",
    url: "https://eea.europa.eu",
  },
  eurostat: {
    name: "Eurostat",
    description: "EU statistical open data (JSON-stat API).",
    url: "https://ec.europa.eu/eurostat",
  },
  osm: {
    name: "OpenStreetMap",
    description: "Open geospatial features (Overpass + Nominatim APIs).",
    url: "https://openstreetmap.org",
  },
  "copernicus-dataspace": {
    name: "Sentinel-2 & Sentinel-5P",
    description: "Copernicus Data Space STAC catalog for Sentinel products.",
    url: "https://dataspace.copernicus.eu",
  },
};

const HEALTH_TIMEOUT_MS = 8_000;

export function getBackendUrl(): string {
  return (
    process.env.BACKEND_URL ??
    process.env.NEXT_PUBLIC_BACKEND_URL ??
    "http://localhost:8000"
  ).replace(/\/$/, "");
}

export function getScorpioUrl(): string {
  return (
    process.env.SCORPIO_URL ??
    process.env.NEXT_PUBLIC_SCORPIO_URL ??
    "http://localhost:9090"
  ).replace(/\/$/, "");
}

export function getGeoServerUrl(): string {
  return (
    process.env.GEOSERVER_URL ??
    process.env.NEXT_PUBLIC_GEOSERVER_URL ??
    "http://127.0.0.1:8081"
  ).replace(/\/$/, "");
}

type FetchOutcome =
  | { ok: true; response: Response; latencyMs: number }
  | { ok: false; error: string; latencyMs: number };

async function timedFetch(
  url: string,
  init?: RequestInit,
): Promise<FetchOutcome> {
  const started = Date.now();
  try {
    const response = await fetch(url, {
      ...init,
      cache: "no-store",
      signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS),
    });
    return { ok: true, response, latencyMs: Date.now() - started };
  } catch (error) {
    return {
      ok: false,
      error: formatFetchError(error, url),
      latencyMs: Date.now() - started,
    };
  }
}

function formatFetchError(error: unknown, url: string): string {
  if (error instanceof Error) {
    if (error.name === "TimeoutError" || error.name === "AbortError") {
      return `Timed out after ${HEALTH_TIMEOUT_MS / 1000}s`;
    }
    return error.message;
  }
  return `Could not reach ${url}`;
}

function mapDependencyStatus(value: string | undefined): ServiceStatus {
  if (value === "ok") {
    return "ok";
  }
  if (value === "not_configured") {
    return "not_configured";
  }
  return "unavailable";
}

function dependencyMessage(
  status: ServiceStatus,
  value: string | undefined,
): string | undefined {
  if (status === "ok") {
    return "Responding";
  }
  if (status === "not_configured") {
    return "Not configured in the API environment";
  }
  return value ? `Reported as ${value}` : "Unavailable";
}

function computeOverall(
  services: ServiceCheck[],
  sources: ServiceCheck[],
): PlatformHealth["overall"] {
  const configured = [...services, ...sources].filter(
    (s) => s.status !== "not_configured",
  );
  const unavailable = configured.filter((s) => s.status === "unavailable");

  if (unavailable.length === 0) {
    return "healthy";
  }

  const critical = new Set(["api", "keycloak"]);
  if (unavailable.some((s) => critical.has(s.id))) {
    return "unhealthy";
  }

  return "degraded";
}

function mapSourceStatus(source: BackendSourceHealth): ServiceStatus {
  if (!source.configured) {
    return "not_configured";
  }
  if (source.reachable === false) {
    return "unavailable";
  }
  if (source.reachable === true) {
    return "ok";
  }
  return "ok";
}

function sourceMessage(
  source: BackendSourceHealth,
  status: ServiceStatus,
): string | undefined {
  if (source.detail) {
    return source.detail;
  }
  if (status === "ok") {
    return "Reachable";
  }
  if (status === "not_configured") {
    return "Missing credentials or base URL";
  }
  return "Unavailable";
}

function mapSourceHealth(source: BackendSourceHealth): ServiceCheck {
  const fallback = SOURCE_FALLBACKS[source.source_id];
  const status = mapSourceStatus(source);

  return {
    id: `source-${source.source_id}`,
    name: source.name ?? fallback?.name ?? source.source_id,
    description: source.description ?? fallback?.description ?? "External data source",
    status,
    endpoint: source.url ?? fallback?.url ?? source.source_id,
    latencyMs: null,
    message: sourceMessage(source, status),
  };
}

function unavailableSourceChecks(message: string): ServiceCheck[] {
  return Object.entries(SOURCE_FALLBACKS).map(([sourceId, meta]) => ({
    id: `source-${sourceId}`,
    name: meta.name,
    description: meta.description,
    status: "unavailable" as const,
    endpoint: meta.url,
    latencyMs: null,
    message,
  }));
}

function mapSourceHealthList(sources: BackendSourceHealth[] | undefined): ServiceCheck[] {
  if (!sources?.length) {
    return unavailableSourceChecks("No source health data returned by the API");
  }
  return sources.map(mapSourceHealth);
}

function platformServiceChecks(
  payload: BackendHealthResponse | undefined,
  unavailableMessage?: string,
): ServiceCheck[] {
  const catalogEndpoint = `${getBackendUrl()}/catalog.jsonld`;
  const edcEndpoint =
    process.env.EDC_MANAGEMENT_URL ??
    process.env.NEXT_PUBLIC_EDC_MANAGEMENT_URL ??
    "EDC_MANAGEMENT_URL not set";

  if (!payload) {
    const message = unavailableMessage ?? "Check requires a running REST API";
    return [
      {
        id: "catalog",
        name: "Open data catalog",
        description: "DCAT-AP 3.0 metadata served by the REST API",
        status: "unavailable",
        endpoint: catalogEndpoint,
        latencyMs: null,
        message,
      },
      {
        id: "edc",
        name: "Eclipse Dataspace Connector",
        description: "Cross-border dataspace connector (SIMPL federation)",
        status: "unavailable",
        endpoint: edcEndpoint,
        latencyMs: null,
        message,
      },
    ];
  }

  const catalogStatus = mapDependencyStatus(payload.catalog);
  const edcStatus = mapDependencyStatus(payload.edc);

  return [
    {
      id: "catalog",
      name: "Open data catalog",
      description: "DCAT-AP 3.0 metadata served by the REST API",
      status: catalogStatus,
      endpoint: catalogEndpoint,
      latencyMs: null,
      message: dependencyMessage(catalogStatus, payload.catalog),
    },
    {
      id: "edc",
      name: "Eclipse Dataspace Connector",
      description: "Cross-border dataspace connector (SIMPL federation)",
      status: edcStatus,
      endpoint: edcEndpoint,
      latencyMs: null,
      message: dependencyMessage(edcStatus, payload.edc),
    },
  ];
}

async function checkBackendServices(): Promise<{
  services: ServiceCheck[];
  sources: ServiceCheck[];
}> {
  const backendUrl = getBackendUrl();
  const healthUrl = `${backendUrl}/health`;
  const outcome = await timedFetch(healthUrl);

  if (!outcome.ok) {
    const [scorpioFallback, geoserverFallback] = await Promise.all([
      checkScorpioDirect(),
      checkGeoServerDirect(),
    ]);

    return {
      services: [
        {
          id: "api",
          name: "REST API",
          description: "FastAPI application backend",
          status: "unavailable",
          endpoint: healthUrl,
          latencyMs: outcome.latencyMs,
          message: outcome.error,
        },
        {
          id: "database",
          name: "PostgreSQL",
          description: "Application database (ParadeDB + TimescaleDB)",
          status: "unavailable",
          endpoint: backendUrl,
          latencyMs: null,
          message: "Check requires a running REST API",
        },
        {
          id: "garage",
          name: "Garage",
          description: "S3-compatible object storage for media and exports",
          status: "unavailable",
          endpoint:
            process.env.GARAGE_S3_ENDPOINT ??
            process.env.NEXT_PUBLIC_GARAGE_S3_ENDPOINT ??
            "http://localhost:3900",
          latencyMs: null,
          message: "Check requires a running REST API",
        },
        scorpioFallback,
        geoserverFallback,
        ...platformServiceChecks(undefined),
      ],
      sources: unavailableSourceChecks("Check requires a running REST API"),
    };
  }

  let payload: BackendHealthResponse = {};
  try {
    payload = (await outcome.response.json()) as BackendHealthResponse;
  } catch {
    return {
      services: [
        {
          id: "api",
          name: "REST API",
          description: "FastAPI application backend",
          status: "unavailable",
          endpoint: healthUrl,
          latencyMs: outcome.latencyMs,
          message: "Health endpoint returned invalid JSON",
        },
        ...platformServiceChecks(undefined, "Health endpoint returned invalid JSON"),
      ],
      sources: unavailableSourceChecks("Health endpoint returned invalid JSON"),
    };
  }

  const apiStatus: ServiceStatus = outcome.response.ok ? "ok" : "unavailable";
  const databaseStatus = mapDependencyStatus(payload.database);
  const garageStatus = mapDependencyStatus(payload.garage);
  const scorpioStatus = mapDependencyStatus(payload.scorpio);
  const geoserverStatus = mapDependencyStatus(payload.geoserver);

  let scorpioCheck: ServiceCheck = {
    id: "scorpio",
    name: "Scorpio",
    description: "FIWARE NGSI-LD context broker",
    status: scorpioStatus,
    endpoint: `${getScorpioUrl()}/ngsi-ld/v1`,
    latencyMs: null,
    message: dependencyMessage(scorpioStatus, payload.scorpio),
  };

  if (scorpioStatus === "unavailable" && payload.scorpio !== "not_configured") {
    scorpioCheck = await checkScorpioDirect();
  }

  const geoserverEndpoint = `${getGeoServerUrl()}/geoserver/web/`;
  let geoserverCheck: ServiceCheck = {
    id: "geoserver",
    name: "GeoServer",
    description: "OGC WMS/WFS map services and reference geodata layers",
    status: geoserverStatus,
    endpoint: geoserverEndpoint,
    latencyMs: null,
    message: dependencyMessage(geoserverStatus, payload.geoserver),
  };

  if (geoserverStatus === "unavailable") {
    geoserverCheck = await checkGeoServerDirect();
  }

  return {
    services: [
      {
        id: "api",
        name: "REST API",
        description: "FastAPI application backend",
        status: apiStatus,
        endpoint: healthUrl,
        latencyMs: outcome.latencyMs,
        message: apiStatus === "ok" ? "Responding" : `HTTP ${outcome.response.status}`,
      },
      {
        id: "database",
        name: "PostgreSQL",
        description: "Application database (ParadeDB + TimescaleDB)",
        status: databaseStatus,
        endpoint: backendUrl,
        latencyMs: null,
        message: dependencyMessage(databaseStatus, payload.database),
      },
      {
        id: "garage",
        name: "Garage",
        description: "S3-compatible object storage for media and exports",
        status: garageStatus,
        endpoint:
          process.env.GARAGE_S3_ENDPOINT ??
          process.env.NEXT_PUBLIC_GARAGE_S3_ENDPOINT ??
          "http://localhost:3900",
        latencyMs: null,
        message: dependencyMessage(garageStatus, payload.garage),
      },
      scorpioCheck,
      geoserverCheck,
      ...platformServiceChecks(payload),
    ],
    sources: mapSourceHealthList(payload.sources),
  };
}

async function checkScorpioDirect(): Promise<ServiceCheck> {
  const scorpioUrl = getScorpioUrl();
  const endpoint = `${scorpioUrl}/ngsi-ld/v1/entities?limit=1`;
  const outcome = await timedFetch(endpoint, {
    headers: { Accept: "application/ld+json" },
  });

  if (!outcome.ok) {
    return {
      id: "scorpio",
      name: "Scorpio",
      description: "FIWARE NGSI-LD context broker",
      status: "unavailable",
      endpoint: `${scorpioUrl}/ngsi-ld/v1`,
      latencyMs: outcome.latencyMs,
      message: outcome.error,
    };
  }

  const responding =
    outcome.response.ok || outcome.response.status === 400;

  return {
    id: "scorpio",
    name: "Scorpio",
    description: "FIWARE NGSI-LD context broker",
    status: responding ? "ok" : "unavailable",
    endpoint: `${scorpioUrl}/ngsi-ld/v1`,
    latencyMs: outcome.latencyMs,
    message: responding
      ? "NGSI-LD API responding"
      : `HTTP ${outcome.response.status}`,
  };
}

async function checkGeoServerDirect(): Promise<ServiceCheck> {
  const geoserverUrl = getGeoServerUrl();
  const endpoint = `${geoserverUrl}/geoserver/web/`;
  const outcome = await timedFetch(endpoint);

  if (!outcome.ok) {
    return {
      id: "geoserver",
      name: "GeoServer",
      description: "OGC WMS/WFS map services and reference geodata layers",
      status: "unavailable",
      endpoint,
      latencyMs: outcome.latencyMs,
      message: outcome.error,
    };
  }

  return {
    id: "geoserver",
    name: "GeoServer",
    description: "OGC WMS/WFS map services and reference geodata layers",
    status: outcome.response.ok ? "ok" : "unavailable",
    endpoint,
    latencyMs: outcome.latencyMs,
    message: outcome.response.ok
      ? "Web console responding"
      : `HTTP ${outcome.response.status}`,
  };
}

async function checkKeycloak(): Promise<ServiceCheck> {
  const config = getKeycloakConfig();
  const endpoint = `${config.url}/realms/${config.realm}`;
  const outcome = await timedFetch(endpoint);

  if (!outcome.ok) {
    return {
      id: "keycloak",
      name: "Keycloak",
      description: "OAuth2 / OpenID Connect identity provider",
      status: "unavailable",
      endpoint,
      latencyMs: outcome.latencyMs,
      message: outcome.error,
    };
  }

  return {
    id: "keycloak",
    name: "Keycloak",
    description: "OAuth2 / OpenID Connect identity provider",
    status: outcome.response.ok ? "ok" : "unavailable",
    endpoint,
    latencyMs: outcome.latencyMs,
    message: outcome.response.ok
      ? `Realm "${config.realm}" available`
      : `HTTP ${outcome.response.status}`,
  };
}

export async function checkPlatformHealth(): Promise<PlatformHealth> {
  const [backend, keycloak] = await Promise.all([
    checkBackendServices(),
    checkKeycloak(),
  ]);

  const services = [...backend.services, keycloak];
  const sources = backend.sources;

  return {
    checkedAt: new Date().toISOString(),
    overall: computeOverall(services, sources),
    services,
    sources,
  };
}
