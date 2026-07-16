import type { BrowserContext } from "@playwright/test";

/** Must match `SESSION_COOKIE` in `lib/session-core.ts`. */
export const SESSION_COOKIE = "geotwin_session";

type MockSession = {
  accessToken: string;
  expiresAt: number;
  rememberMe: boolean;
  realm?: string;
};

function encodeBase64Url(value: string): string {
  return Buffer.from(value, "utf8").toString("base64url");
}

/** Unsigned JWT payload — decoded by `userFromAccessToken` without Keycloak. */
export function buildMockAccessToken(): string {
  const header = encodeBase64Url(JSON.stringify({ alg: "none", typ: "JWT" }));
  const payload = encodeBase64Url(
    JSON.stringify({
      sub: "a11y-demo-user",
      preferred_username: "demo",
      email: "demo@example.com",
      name: "Demo User",
      iss: "http://127.0.0.1:8080/realms/nestos",
      pilotCase: "nestos",
      realm_access: {
        roles: ["admin", "researcher", "operator", "offline_access"],
      },
    }),
  );
  return `${header}.${payload}.`;
}

export function buildMockSession(): MockSession {
  return {
    accessToken: buildMockAccessToken(),
    expiresAt: Date.now() + 60 * 60 * 1000,
    rememberMe: true,
    realm: "nestos",
  };
}

export async function applyMockAuth(
  context: BrowserContext,
  baseURL: string,
): Promise<void> {
  const { hostname } = new URL(baseURL);
  await context.addCookies([
    {
      name: SESSION_COOKIE,
      value: JSON.stringify(buildMockSession()),
      domain: hostname,
      path: "/",
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);
}

export function isKeycloakUnavailableError(message: string): boolean {
  return (
    message.includes("Keycloak is not reachable") ||
    message.includes("Login failed (503)")
  );
}
