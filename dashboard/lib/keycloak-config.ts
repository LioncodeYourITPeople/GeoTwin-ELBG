import {
  isPilotRealm,
  normalizePilotRealm,
  parsePilotRealms,
  type PilotRealm,
} from "@/lib/pilots";

export type KeycloakPublicConfig = {
  url: string;
  /** Default / primary realm (first in the configured list). */
  realm: string;
  realms: PilotRealm[];
  clientId: string;
};

export function getKeycloakPublicConfig(): KeycloakPublicConfig {
  const url =
    process.env.KEYCLOAK_URL ??
    process.env.NEXT_PUBLIC_KEYCLOAK_URL ??
    "http://127.0.0.1:8080";

  const realms = parsePilotRealms(
    process.env.NEXT_PUBLIC_KEYCLOAK_REALMS ??
      process.env.KEYCLOAK_REALMS ??
      process.env.NEXT_PUBLIC_KEYCLOAK_REALM ??
      process.env.KEYCLOAK_REALM,
  );

  const legacyRealm = process.env.NEXT_PUBLIC_KEYCLOAK_REALM;
  const realm = isPilotRealm(legacyRealm)
    ? normalizePilotRealm(legacyRealm)
    : realms[0];

  return {
    url: url.replace(/\/$/, ""),
    realm,
    realms,
    clientId:
      process.env.NEXT_PUBLIC_KEYCLOAK_CLIENT_ID ?? "geotwin-dashboard",
  };
}

export function keycloakConfigForRealm(realm: string): KeycloakPublicConfig {
  const base = getKeycloakPublicConfig();
  return {
    ...base,
    realm: normalizePilotRealm(realm, base.realm as PilotRealm),
  };
}

export function keycloakTokenUrl(config: KeycloakPublicConfig): string {
  return `${config.url}/realms/${config.realm}/protocol/openid-connect/token`;
}

export function keycloakForgotPasswordUrl(config: KeycloakPublicConfig): string {
  const params = new URLSearchParams({
    client_id: config.clientId,
  });
  return `${config.url}/realms/${config.realm}/login-actions/reset-credentials?${params}`;
}

export function keycloakAccountUrl(config: KeycloakPublicConfig): string {
  return `${config.url}/realms/${config.realm}/account/`;
}
