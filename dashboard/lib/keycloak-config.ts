export type KeycloakPublicConfig = {
  url: string;
  realm: string;
  clientId: string;
};

export function getKeycloakPublicConfig(): KeycloakPublicConfig {
  const url =
    process.env.KEYCLOAK_URL ??
    process.env.NEXT_PUBLIC_KEYCLOAK_URL ??
    "http://127.0.0.1:8080";

  return {
    url: url.replace(/\/$/, ""),
    realm: process.env.NEXT_PUBLIC_KEYCLOAK_REALM ?? "geotwin",
    clientId:
      process.env.NEXT_PUBLIC_KEYCLOAK_CLIENT_ID ?? "geotwin-dashboard",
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
