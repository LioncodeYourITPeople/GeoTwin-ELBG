import "server-only";

import {
  getKeycloakPublicConfig,
  keycloakConfigForRealm,
} from "@/lib/keycloak-config";
import { refreshAccessToken as refreshTokens } from "@/lib/keycloak-token";
import { normalizePilotRealm, type PilotRealm } from "@/lib/pilots";

export type KeycloakConfig = ReturnType<typeof getKeycloakPublicConfig> & {
  adminUsername: string;
  adminPassword: string;
};

export type KeycloakTokens = {
  access_token: string;
  refresh_token?: string;
  expires_in: number;
  token_type: string;
};

export type KeycloakUserInfo = {
  sub: string;
  email?: string;
  name?: string;
  preferred_username?: string;
};

export function getKeycloakConfig(realm?: string): KeycloakConfig {
  const publicConfig = realm
    ? keycloakConfigForRealm(realm)
    : getKeycloakPublicConfig();
  return {
    ...publicConfig,
    adminUsername: process.env.KEYCLOAK_ADMIN_USERNAME ?? "admin",
    adminPassword: process.env.KEYCLOAK_ADMIN_PASSWORD ?? "admin",
  };
}

function realmBase(config: KeycloakConfig): string {
  return `${config.url}/realms/${config.realm}`;
}

const KEYCLOAK_FETCH_TIMEOUT_MS = 15_000;

async function keycloakFetch(
  url: string,
  init?: RequestInit,
): Promise<Response> {
  try {
    return await fetch(url, {
      ...init,
      signal: AbortSignal.timeout(KEYCLOAK_FETCH_TIMEOUT_MS),
    });
  } catch (error) {
    const { url: keycloakUrl } = getKeycloakConfig();
    if (
      error instanceof Error &&
      (error.name === "TimeoutError" || error.name === "AbortError")
    ) {
      throw new Error(
        `Keycloak at ${keycloakUrl} did not respond within ${KEYCLOAK_FETCH_TIMEOUT_MS / 1000}s. ` +
          "Check make keycloak.logs — the server may be restarting.",
      );
    }
    throw new Error(
      `Keycloak is not reachable at ${keycloakUrl}. ` +
        "Run make keycloak.up and wait until make keycloak.wait succeeds.",
    );
  }
}

export function isKeycloakConnectivityError(message: string): boolean {
  return (
    message.includes("Keycloak is not reachable") ||
    message.includes("did not respond within")
  );
}

async function realmExists(config: KeycloakConfig): Promise<boolean> {
  const response = await keycloakFetch(`${config.url}/realms/${config.realm}`);
  return response.ok;
}

export async function ensureRealmReady(realm?: string): Promise<void> {
  const config = getKeycloakConfig(realm);
  if (await realmExists(config)) {
    return;
  }

  throw new Error(
    `Keycloak realm "${config.realm}" is not configured. ` +
      "Recreate Keycloak to import it: make keycloak.reimport && make keycloak.wait",
  );
}

export async function loginWithPassword(
  username: string,
  password: string,
  realm: string,
): Promise<KeycloakTokens> {
  const config = getKeycloakConfig(realm);
  await ensureRealmReady(realm);
  const body = new URLSearchParams({
    grant_type: "password",
    client_id: config.clientId,
    username,
    password,
    scope: "openid profile email",
  });

  const response = await keycloakFetch(
    `${realmBase(config)}/protocol/openid-connect/token`,
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
      cache: "no-store",
    },
  );

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(parseKeycloakError(detail) ?? "Invalid email or password");
  }

  return (await response.json()) as KeycloakTokens;
}

export type LoginResult = {
  tokens: KeycloakTokens;
  realm: PilotRealm;
};

/**
 * Authenticate against configured pilot realms until one accepts the credentials.
 * Used at login so users (and admins) do not pick a municipality.
 */
export async function loginWithPasswordAcrossRealms(
  username: string,
  password: string,
): Promise<LoginResult> {
  const realms = getKeycloakPublicConfig().realms;
  let lastError: Error | null = null;
  let sawConnectivityError = false;

  for (const realm of realms) {
    try {
      const tokens = await loginWithPassword(username, password, realm);
      return { tokens, realm };
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      if (isKeycloakConnectivityError(message)) {
        sawConnectivityError = true;
        lastError = error instanceof Error ? error : new Error(message);
        continue;
      }
      lastError = error instanceof Error ? error : new Error(message);
    }
  }

  if (sawConnectivityError && lastError) {
    throw lastError;
  }
  throw lastError ?? new Error("Invalid email or password");
}

export async function refreshAccessToken(
  refreshToken: string,
  realm?: string,
): Promise<KeycloakTokens> {
  return refreshTokens(refreshToken, getKeycloakConfig(realm));
}

export async function fetchUserInfo(
  accessToken: string,
  realm?: string,
): Promise<KeycloakUserInfo> {
  const config = getKeycloakConfig(realm);
  const response = await keycloakFetch(
    `${realmBase(config)}/protocol/openid-connect/userinfo`,
    {
      headers: { Authorization: `Bearer ${accessToken}` },
      cache: "no-store",
    },
  );

  if (!response.ok) {
    throw new Error("Session expired");
  }

  return (await response.json()) as KeycloakUserInfo;
}

export async function registerUser(input: {
  email: string;
  username: string;
  password: string;
  firstName?: string;
  lastName?: string;
  realm: string;
}): Promise<void> {
  const pilot = normalizePilotRealm(input.realm) as PilotRealm;
  const config = getKeycloakConfig(pilot);
  await ensureRealmReady(pilot);
  const adminToken = await getAdminToken(config);

  const createResponse = await keycloakFetch(
    `${config.url}/admin/realms/${config.realm}/users`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${adminToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        username: input.username,
        email: input.email,
        firstName: input.firstName ?? input.username,
        lastName: input.lastName ?? "",
        enabled: true,
        emailVerified: true,
        attributes: {
          pilotCase: [pilot],
        },
      }),
      cache: "no-store",
    },
  );

  if (createResponse.status === 409) {
    throw new Error("An account with this email or username already exists");
  }

  if (!createResponse.ok) {
    const detail = await createResponse.text();
    throw new Error(
      parseKeycloakError(detail) ?? "Could not create account. Check Keycloak setup.",
    );
  }

  const location = createResponse.headers.get("Location");
  const userId = location?.split("/").pop();
  if (!userId) {
    throw new Error("Account was created but Keycloak did not return a user id");
  }

  const passwordResponse = await keycloakFetch(
    `${config.url}/admin/realms/${config.realm}/users/${userId}/reset-password`,
    {
      method: "PUT",
      headers: {
        Authorization: `Bearer ${adminToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        type: "password",
        value: input.password,
        temporary: false,
      }),
      cache: "no-store",
    },
  );

  if (!passwordResponse.ok) {
    const detail = await passwordResponse.text();
    throw new Error(
      parseKeycloakError(detail) ?? "Account created but password could not be set",
    );
  }
}

async function getAdminToken(config: KeycloakConfig): Promise<string> {
  const body = new URLSearchParams({
    grant_type: "password",
    client_id: "admin-cli",
    username: config.adminUsername,
    password: config.adminPassword,
  });

  const response = await keycloakFetch(
    `${config.url}/realms/master/protocol/openid-connect/token`,
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
      cache: "no-store",
    },
  );

  if (!response.ok) {
    throw new Error(
      "Keycloak admin login failed. Is Keycloak running with the expected admin credentials?",
    );
  }

  const payload = (await response.json()) as { access_token: string };
  return payload.access_token;
}

function parseKeycloakError(raw: string): string | null {
  try {
    const data = JSON.parse(raw) as {
      error_description?: string;
      errorMessage?: string;
    };
    return data.error_description ?? data.errorMessage ?? null;
  } catch {
    return null;
  }
}

type KeycloakUserSummary = {
  id: string;
};

async function findUserByIdentifier(
  config: KeycloakConfig,
  adminToken: string,
  identifier: string,
): Promise<KeycloakUserSummary | null> {
  const base = `${config.url}/admin/realms/${config.realm}/users`;
  const headers = {
    Authorization: `Bearer ${adminToken}`,
  };

  for (const [field, value] of [
    ["username", identifier],
    ...(identifier.includes("@") ? [["email", identifier] as const] : []),
  ]) {
    const params = new URLSearchParams({
      [field]: value,
      exact: "true",
      max: "1",
    });
    const response = await keycloakFetch(`${base}?${params}`, {
      headers,
      cache: "no-store",
    });

    if (!response.ok) {
      continue;
    }

    const users = (await response.json()) as KeycloakUserSummary[];
    if (users.length > 0) {
      return users[0];
    }
  }

  return null;
}

export async function requestPasswordReset(
  identifier: string,
  redirectUri: string,
  realm: string,
): Promise<boolean> {
  const config = getKeycloakConfig(realm);
  await ensureRealmReady(realm);
  const adminToken = await getAdminToken(config);
  const user = await findUserByIdentifier(config, adminToken, identifier.trim());

  if (!user) {
    return false;
  }

  const params = new URLSearchParams({
    client_id: config.clientId,
    redirect_uri: redirectUri,
  });
  const response = await keycloakFetch(
    `${config.url}/admin/realms/${config.realm}/users/${user.id}/execute-actions-email?${params}`,
    {
      method: "PUT",
      headers: {
        Authorization: `Bearer ${adminToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(["UPDATE_PASSWORD"]),
      cache: "no-store",
    },
  );

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(
      parseKeycloakError(detail) ??
        "Could not send password reset email. Check Keycloak email settings.",
    );
  }
  return true;
}

/** Try each pilot realm until the user is found (or all realms have been checked). */
export async function requestPasswordResetAcrossRealms(
  identifier: string,
  redirectUri: string,
): Promise<void> {
  const realms = getKeycloakPublicConfig().realms;
  let lastError: Error | null = null;

  for (const realm of realms) {
    try {
      const sent = await requestPasswordReset(identifier, redirectUri, realm);
      if (sent) {
        return;
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      if (isKeycloakConnectivityError(message)) {
        lastError = error instanceof Error ? error : new Error(message);
        continue;
      }
      throw error instanceof Error ? error : new Error(message);
    }
  }

  if (lastError) {
    throw lastError;
  }
  // No matching user in any realm — still return silently (no account enumeration).
}
