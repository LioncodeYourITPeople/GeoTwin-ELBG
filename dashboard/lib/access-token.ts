import type { AuthUser } from "@/lib/session";
import { isPilotRealm, normalizePilotRealm } from "@/lib/pilots";

type AccessTokenClaims = {
  sub?: string;
  email?: string;
  name?: string;
  preferred_username?: string;
  iss?: string;
  pilotCase?: string;
  pilot_case?: string;
  realm_access?: { roles?: string[] };
  resource_access?: Record<string, { roles?: string[] }>;
};

function decodePayload(accessToken: string): AccessTokenClaims | null {
  const parts = accessToken.split(".");
  if (parts.length < 2) {
    return null;
  }

  try {
    return JSON.parse(
      Buffer.from(parts[1], "base64url").toString("utf8"),
    ) as AccessTokenClaims;
  } catch {
    return null;
  }
}

function realmFromIssuer(iss: string | undefined): string | null {
  if (!iss) {
    return null;
  }
  const marker = "/realms/";
  const idx = iss.lastIndexOf(marker);
  if (idx < 0) {
    return null;
  }
  const realm = iss.slice(idx + marker.length).replace(/\/+$/, "").toLowerCase();
  return realm || null;
}

export function pilotCaseFromAccessToken(accessToken: string): string | null {
  const payload = decodePayload(accessToken);
  if (!payload) {
    return null;
  }
  const fromIss = realmFromIssuer(payload.iss);
  if (fromIss && isPilotRealm(fromIss)) {
    return normalizePilotRealm(fromIss);
  }
  const value = payload.pilotCase ?? payload.pilot_case;
  if (typeof value === "string" && value.trim()) {
    return value.trim().toLowerCase();
  }
  return null;
}

export function realmFromAccessToken(accessToken: string): string | null {
  const payload = decodePayload(accessToken);
  if (!payload) {
    return null;
  }
  return realmFromIssuer(payload.iss);
}

export function rolesFromAccessToken(accessToken: string): string[] {
  const payload = decodePayload(accessToken);
  if (!payload) {
    return [];
  }

  const roles = new Set<string>();
  for (const role of payload.realm_access?.roles ?? []) {
    roles.add(role);
  }

  const clientIds = [
    process.env.KEYCLOAK_CLIENT_ID,
    process.env.NEXT_PUBLIC_KEYCLOAK_CLIENT_ID,
    payload.resource_access ? Object.keys(payload.resource_access) : [],
  ]
    .flat()
    .filter(Boolean) as string[];

  for (const clientId of clientIds) {
    for (const role of payload.resource_access?.[clientId]?.roles ?? []) {
      roles.add(role);
    }
  }

  return [...roles].sort();
}

export function userFromAccessToken(accessToken: string): AuthUser | null {
  const payload = decodePayload(accessToken);
  if (!payload?.sub) {
    return null;
  }

  return {
    sub: String(payload.sub),
    email: payload.email ?? null,
    name: payload.name ?? null,
    username: payload.preferred_username ?? null,
    roles: rolesFromAccessToken(accessToken),
    pilotCase: pilotCaseFromAccessToken(accessToken),
    realm: realmFromAccessToken(accessToken),
  };
}
