import "server-only";

import {
  DEFAULT_GEOTWIN_ROLE,
  filterManageableRoles,
  type GeotwinManageableRole,
} from "@/lib/geotwin-roles";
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
    const hint =
      keycloakUrl.includes("keycloak:") || keycloakUrl.includes("host.docker.internal")
        ? " If the admin UI loads in your browser but login fails, Keycloak may be crash-looping (check docker logs on the keycloak service — often low Docker RAM with Scorpio + API). Try: docker compose stop scorpio scorpio-db && docker compose up -d keycloak dashboard"
        : " Run make keycloak.up and wait until make keycloak.wait succeeds. For host-run dashboard use KEYCLOAK_URL=http://127.0.0.1:8080 in dashboard/.env.local (not http://keycloak:8080).";
    throw new Error(`Keycloak is not reachable at ${keycloakUrl}.${hint}`);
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

export type ManagedKeycloakUser = {
  id: string;
  username: string;
  email: string;
  firstName: string;
  lastName: string;
  enabled: boolean;
  emailVerified: boolean;
  pilotCase: string | null;
  roles: GeotwinManageableRole[];
  createdTimestamp?: number;
};

type KeycloakAdminUser = {
  id: string;
  username?: string;
  email?: string;
  firstName?: string;
  lastName?: string;
  enabled?: boolean;
  emailVerified?: boolean;
  attributes?: Record<string, string[]>;
  createdTimestamp?: number;
};

type KeycloakRealmRole = {
  id: string;
  name: string;
  description?: string;
};

function attributeValue(
  attributes: Record<string, string[]> | undefined,
  key: string,
): string | null {
  const values = attributes?.[key];
  if (!values?.length) {
    return null;
  }
  return values[0] ?? null;
}

function toManagedUser(
  user: KeycloakAdminUser,
  roles: GeotwinManageableRole[],
): ManagedKeycloakUser {
  return {
    id: user.id,
    username: user.username ?? "",
    email: user.email ?? "",
    firstName: user.firstName ?? "",
    lastName: user.lastName ?? "",
    enabled: user.enabled ?? false,
    emailVerified: user.emailVerified ?? false,
    pilotCase: attributeValue(user.attributes, "pilotCase"),
    roles,
    createdTimestamp: user.createdTimestamp,
  };
}

async function adminContext(realm: string): Promise<{
  config: KeycloakConfig;
  adminToken: string;
  pilot: PilotRealm;
}> {
  const pilot = normalizePilotRealm(realm) as PilotRealm;
  const config = getKeycloakConfig(pilot);
  await ensureRealmReady(pilot);
  const adminToken = await getAdminToken(config);
  return { config, adminToken, pilot };
}

function usersBase(config: KeycloakConfig): string {
  return `${config.url}/admin/realms/${config.realm}/users`;
}

async function fetchUserRealmRoles(
  config: KeycloakConfig,
  adminToken: string,
  userId: string,
): Promise<GeotwinManageableRole[]> {
  const response = await keycloakFetch(
    `${usersBase(config)}/${userId}/role-mappings/realm`,
    {
      headers: { Authorization: `Bearer ${adminToken}` },
      cache: "no-store",
    },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(
      parseKeycloakError(detail) ?? "Could not load user roles",
    );
  }
  const mapped = (await response.json()) as KeycloakRealmRole[];
  return filterManageableRoles(mapped.map((role) => role.name));
}

async function getRealmRole(
  config: KeycloakConfig,
  adminToken: string,
  roleName: string,
): Promise<KeycloakRealmRole> {
  const response = await keycloakFetch(
    `${config.url}/admin/realms/${config.realm}/roles/${encodeURIComponent(roleName)}`,
    {
      headers: { Authorization: `Bearer ${adminToken}` },
      cache: "no-store",
    },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(
      parseKeycloakError(detail) ?? `Realm role "${roleName}" not found`,
    );
  }
  return (await response.json()) as KeycloakRealmRole;
}

async function setUserPasswordInternal(
  config: KeycloakConfig,
  adminToken: string,
  userId: string,
  password: string,
  temporary = false,
): Promise<void> {
  const response = await keycloakFetch(
    `${usersBase(config)}/${userId}/reset-password`,
    {
      method: "PUT",
      headers: {
        Authorization: `Bearer ${adminToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        type: "password",
        value: password,
        temporary,
      }),
      cache: "no-store",
    },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(
      parseKeycloakError(detail) ?? "Could not set password",
    );
  }
}

export async function listManagedUsers(
  realm: string,
  options: { search?: string; first?: number; max?: number } = {},
): Promise<ManagedKeycloakUser[]> {
  const { config, adminToken } = await adminContext(realm);
  const params = new URLSearchParams({
    first: String(options.first ?? 0),
    max: String(options.max ?? 50),
  });
  if (options.search?.trim()) {
    params.set("search", options.search.trim());
  }

  const response = await keycloakFetch(`${usersBase(config)}?${params}`, {
    headers: { Authorization: `Bearer ${adminToken}` },
    cache: "no-store",
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(parseKeycloakError(detail) ?? "Could not list users");
  }

  const users = (await response.json()) as KeycloakAdminUser[];
  return Promise.all(
    users.map(async (user) => {
      const roles = await fetchUserRealmRoles(config, adminToken, user.id);
      return toManagedUser(user, roles);
    }),
  );
}

export async function getManagedUser(
  realm: string,
  userId: string,
): Promise<ManagedKeycloakUser> {
  const { config, adminToken } = await adminContext(realm);
  const response = await keycloakFetch(`${usersBase(config)}/${userId}`, {
    headers: { Authorization: `Bearer ${adminToken}` },
    cache: "no-store",
  });
  if (response.status === 404) {
    throw new Error("User not found");
  }
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(parseKeycloakError(detail) ?? "Could not load user");
  }
  const user = (await response.json()) as KeycloakAdminUser;
  const roles = await fetchUserRealmRoles(config, adminToken, user.id);
  return toManagedUser(user, roles);
}

export async function setUserRealmRoles(
  realm: string,
  userId: string,
  roleNames: string[],
): Promise<void> {
  const { config, adminToken } = await adminContext(realm);
  const desired = filterManageableRoles(roleNames);
  const current = await fetchUserRealmRoles(config, adminToken, userId);

  const toRemove = current.filter((role) => !desired.includes(role));
  const toAdd = desired.filter((role) => !current.includes(role));

  if (toRemove.length > 0) {
    const payload = await Promise.all(
      toRemove.map((name) => getRealmRole(config, adminToken, name)),
    );
    const response = await keycloakFetch(
      `${usersBase(config)}/${userId}/role-mappings/realm`,
      {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${adminToken}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
        cache: "no-store",
      },
    );
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(parseKeycloakError(detail) ?? "Could not remove roles");
    }
  }

  if (toAdd.length > 0) {
    const payload = await Promise.all(
      toAdd.map((name) => getRealmRole(config, adminToken, name)),
    );
    const response = await keycloakFetch(
      `${usersBase(config)}/${userId}/role-mappings/realm`,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${adminToken}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
        cache: "no-store",
      },
    );
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(parseKeycloakError(detail) ?? "Could not assign roles");
    }
  }
}

export async function createManagedUser(input: {
  email: string;
  username: string;
  password: string;
  firstName?: string;
  lastName?: string;
  realm: string;
  enabled?: boolean;
  roles?: string[];
  pilotCase?: string;
}): Promise<ManagedKeycloakUser> {
  const { config, adminToken, pilot } = await adminContext(input.realm);
  const pilotCase = normalizePilotRealm(input.pilotCase ?? pilot);

  const createResponse = await keycloakFetch(usersBase(config), {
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
      enabled: input.enabled ?? true,
      emailVerified: true,
      attributes: {
        pilotCase: [pilotCase],
      },
    }),
    cache: "no-store",
  });

  if (createResponse.status === 409) {
    throw new Error("An account with this email or username already exists");
  }

  if (!createResponse.ok) {
    const detail = await createResponse.text();
    throw new Error(
      parseKeycloakError(detail) ??
        "Could not create account. Check Keycloak setup.",
    );
  }

  const location = createResponse.headers.get("Location");
  const userId = location?.split("/").pop();
  if (!userId) {
    throw new Error("Account was created but Keycloak did not return a user id");
  }

  await setUserPasswordInternal(
    config,
    adminToken,
    userId,
    input.password,
    false,
  );

  const roles = filterManageableRoles(
    input.roles ?? [DEFAULT_GEOTWIN_ROLE],
  );
  if (roles.length > 0) {
    await setUserRealmRoles(pilot, userId, roles);
  }

  return getManagedUser(pilot, userId);
}

export async function updateManagedUser(
  realm: string,
  userId: string,
  patch: {
    email?: string;
    firstName?: string;
    lastName?: string;
    enabled?: boolean;
    pilotCase?: string;
    roles?: string[];
  },
): Promise<ManagedKeycloakUser> {
  const { config, adminToken, pilot } = await adminContext(realm);
  const existingResponse = await keycloakFetch(`${usersBase(config)}/${userId}`, {
    headers: { Authorization: `Bearer ${adminToken}` },
    cache: "no-store",
  });
  if (existingResponse.status === 404) {
    throw new Error("User not found");
  }
  if (!existingResponse.ok) {
    const detail = await existingResponse.text();
    throw new Error(parseKeycloakError(detail) ?? "Could not load user");
  }

  const existing = (await existingResponse.json()) as KeycloakAdminUser;
  const nextPilot =
    patch.pilotCase !== undefined
      ? normalizePilotRealm(patch.pilotCase)
      : (attributeValue(existing.attributes, "pilotCase") ?? pilot);

  const payload = {
    username: existing.username,
    email: patch.email ?? existing.email,
    firstName: patch.firstName ?? existing.firstName,
    lastName: patch.lastName ?? existing.lastName,
    enabled: patch.enabled ?? existing.enabled,
    emailVerified: existing.emailVerified ?? true,
    attributes: {
      ...(existing.attributes ?? {}),
      pilotCase: [nextPilot],
    },
  };

  const updateResponse = await keycloakFetch(`${usersBase(config)}/${userId}`, {
    method: "PUT",
    headers: {
      Authorization: `Bearer ${adminToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
    cache: "no-store",
  });
  if (!updateResponse.ok) {
    const detail = await updateResponse.text();
    throw new Error(parseKeycloakError(detail) ?? "Could not update user");
  }

  if (patch.roles !== undefined) {
    await setUserRealmRoles(pilot, userId, patch.roles);
  }

  return getManagedUser(pilot, userId);
}

export async function setManagedUserPassword(
  realm: string,
  userId: string,
  password: string,
  temporary = false,
): Promise<void> {
  const { config, adminToken } = await adminContext(realm);
  await setUserPasswordInternal(config, adminToken, userId, password, temporary);
}

export async function deleteManagedUser(
  realm: string,
  userId: string,
): Promise<void> {
  const { config, adminToken } = await adminContext(realm);
  const response = await keycloakFetch(`${usersBase(config)}/${userId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${adminToken}` },
    cache: "no-store",
  });
  if (response.status === 404) {
    throw new Error("User not found");
  }
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(parseKeycloakError(detail) ?? "Could not delete user");
  }
}

export async function registerUser(input: {
  email: string;
  username: string;
  password: string;
  firstName?: string;
  lastName?: string;
  realm: string;
}): Promise<void> {
  await createManagedUser({
    ...input,
    roles: [DEFAULT_GEOTWIN_ROLE],
  });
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
