export const SESSION_COOKIE = "geotwin_session";

/** Populated by middleware when the session is refreshed for the current request. */
export const REFRESHED_SESSION_HEADER = "x-geotwin-refreshed-session";

/** Matches the httpOnly session cookie and Keycloak SSO session max lifespan. */
export const ONE_WEEK_SECONDS = 60 * 60 * 24 * 7;

/** Refresh the access token this long before it expires. */
export const REFRESH_BUFFER_MS = 60_000;

export type SessionData = {
  accessToken: string;
  refreshToken?: string;
  expiresAt: number;
  rememberMe?: boolean;
  /** Keycloak realm that issued the tokens (nestos | sandanski). */
  realm?: string;
};

export function sessionCookieOptions(rememberMe = true) {
  const options = {
    httpOnly: true,
    sameSite: "lax" as const,
    path: "/",
    secure: process.env.NODE_ENV === "production",
  };

  if (rememberMe) {
    return { ...options, maxAge: ONE_WEEK_SECONDS };
  }

  return options;
}

export function cookieOptionsForSession(session: SessionData) {
  return sessionCookieOptions(session.rememberMe ?? true);
}

export function buildSession(
  tokens: {
    access_token: string;
    refresh_token?: string;
    expires_in: number;
  },
  options?: { rememberMe?: boolean; realm?: string },
): SessionData {
  const rememberMe = options?.rememberMe ?? true;
  const expiresAt = Date.now() + tokens.expires_in * 1000 - 30_000;
  // Keep the refresh token regardless of rememberMe so the session can be
  // refreshed silently while the browser is open. rememberMe only controls
  // whether the cookie survives a browser restart (see sessionCookieOptions).
  return {
    accessToken: tokens.access_token,
    refreshToken: tokens.refresh_token,
    expiresAt,
    rememberMe,
    realm: options?.realm,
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
