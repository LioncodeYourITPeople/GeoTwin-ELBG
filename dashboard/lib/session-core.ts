export const SESSION_COOKIE = "geotwin_session";

/** Matches the httpOnly session cookie and Keycloak SSO session max lifespan. */
export const ONE_WEEK_SECONDS = 60 * 60 * 24 * 7;

/** Refresh the access token this long before it expires. */
export const REFRESH_BUFFER_MS = 60_000;

export type SessionData = {
  accessToken: string;
  refreshToken?: string;
  expiresAt: number;
};

export function sessionCookieOptions(maxAge = ONE_WEEK_SECONDS) {
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    path: "/",
    maxAge,
    secure: process.env.NODE_ENV === "production",
  };
}

export function buildSession(tokens: {
  access_token: string;
  refresh_token?: string;
  expires_in: number;
}): SessionData {
  const expiresAt = Date.now() + tokens.expires_in * 1000 - 30_000;
  return {
    accessToken: tokens.access_token,
    refreshToken: tokens.refresh_token,
    expiresAt,
  };
}

export function parseSessionCookie(raw: string): SessionData | null {
  try {
    return JSON.parse(raw) as SessionData;
  } catch {
    return null;
  }
}

export function isSessionExpired(session: SessionData): boolean {
  return session.expiresAt <= Date.now();
}

export function shouldRefreshSession(session: SessionData): boolean {
  return (
    Boolean(session.refreshToken) &&
    session.expiresAt - REFRESH_BUFFER_MS <= Date.now()
  );
}
