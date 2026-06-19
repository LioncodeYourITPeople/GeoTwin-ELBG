import "server-only";

import { getKeycloakConfig } from "@/lib/keycloak";
import type { PlatformHealth, ServiceCheck, ServiceStatus } from "@/lib/health-types";

export type { PlatformHealth, ServiceCheck, ServiceStatus } from "@/lib/health-types";

type BackendHealthResponse = {
  status?: string;
  database?: string;
  garage?: string;
  scorpio?: string;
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

function computeOverall(services: ServiceCheck[]): PlatformHealth["overall"] {
  const configured = services.filter((s) => s.status !== "not_configured");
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

async function checkBackendServices(): Promise<ServiceCheck[]> {
  const backendUrl = getBackendUrl();
  const healthUrl = `${backendUrl}/health`;
  const outcome = await timedFetch(healthUrl);

  if (!outcome.ok) {
    const scorpioFallback = await checkScorpioDirect();

    return [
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
    ];
  }

  let payload: BackendHealthResponse = {};
  try {
    payload = (await outcome.response.json()) as BackendHealthResponse;
  } catch {
    return [
      {
        id: "api",
        name: "REST API",
        description: "FastAPI application backend",
        status: "unavailable",
        endpoint: healthUrl,
        latencyMs: outcome.latencyMs,
        message: "Health endpoint returned invalid JSON",
      },
    ];
  }

  const apiStatus: ServiceStatus = outcome.response.ok ? "ok" : "unavailable";
  const databaseStatus = mapDependencyStatus(payload.database);
  const garageStatus = mapDependencyStatus(payload.garage);
  const scorpioStatus = mapDependencyStatus(payload.scorpio);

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

  return [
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
  ];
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
  const [backendServices, keycloak] = await Promise.all([
    checkBackendServices(),
    checkKeycloak(),
  ]);

  const services = [...backendServices, keycloak];

  return {
    checkedAt: new Date().toISOString(),
    overall: computeOverall(services),
    services,
  };
}
