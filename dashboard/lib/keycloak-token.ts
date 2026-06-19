import {
  getKeycloakPublicConfig,
  keycloakTokenUrl,
  type KeycloakPublicConfig,
} from "@/lib/keycloak-config";

export type KeycloakTokens = {
  access_token: string;
  refresh_token?: string;
  expires_in: number;
  token_type: string;
};

const KEYCLOAK_FETCH_TIMEOUT_MS = 15_000;

async function tokenFetch(
  config: KeycloakPublicConfig,
  body: URLSearchParams,
): Promise<KeycloakTokens> {
  let response: Response;
  try {
    response = await fetch(keycloakTokenUrl(config), {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
      cache: "no-store",
      signal: AbortSignal.timeout(KEYCLOAK_FETCH_TIMEOUT_MS),
    });
  } catch (error) {
    const message =
      error instanceof Error &&
      (error.name === "TimeoutError" || error.name === "AbortError")
        ? `Keycloak at ${config.url} did not respond within ${KEYCLOAK_FETCH_TIMEOUT_MS / 1000}s`
        : `Keycloak is not reachable at ${config.url}`;
    throw new Error(message);
  }

  if (!response.ok) {
    throw new Error("Session expired");
  }

  return (await response.json()) as KeycloakTokens;
}

export async function refreshAccessToken(
  refreshToken: string,
  config: KeycloakPublicConfig = getKeycloakPublicConfig(),
): Promise<KeycloakTokens> {
  const body = new URLSearchParams({
    grant_type: "refresh_token",
    client_id: config.clientId,
    refresh_token: refreshToken,
  });

  return tokenFetch(config, body);
}
