import "server-only";

import { cookies } from "next/headers";

import type { KeycloakUserInfo } from "@/lib/keycloak";
import { fetchUserInfo } from "@/lib/keycloak";
import { userFromAccessToken } from "@/lib/access-token";

export const SESSION_COOKIE = "geotwin_session";

export type SessionData = {
  accessToken: string;
  refreshToken?: string;
  expiresAt: number;
};

export type AuthUser = {
  sub: string;
  email: string | null;
  name: string | null;
  username: string | null;
};

const ONE_WEEK_SECONDS = 60 * 60 * 24 * 7;

export function sessionCookieOptions(maxAge = ONE_WEEK_SECONDS) {
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    path: "/",
    maxAge,
    secure: process.env.NODE_ENV === "production",
  };
}

export async function getSession(): Promise<SessionData | null> {
  const cookieStore = await cookies();
  const raw = cookieStore.get(SESSION_COOKIE)?.value;
  if (!raw) {
    return null;
  }

  try {
    const session = JSON.parse(raw) as SessionData;
    if (session.expiresAt <= Date.now()) {
      return null;
    }
    return session;
  } catch {
    return null;
  }
}

export async function getCurrentUser(): Promise<AuthUser | null> {
  const session = await getSession();
  if (!session) {
    return null;
  }

  const fromToken = userFromAccessToken(session.accessToken);
  if (fromToken) {
    return fromToken;
  }

  try {
    const userInfo = await fetchUserInfo(session.accessToken);
    return mapUserInfo(userInfo);
  } catch {
    await clearSessionCookie();
    return null;
  }
}

export function mapUserInfo(userInfo: KeycloakUserInfo): AuthUser {
  return {
    sub: userInfo.sub,
    email: userInfo.email ?? null,
    name: userInfo.name ?? null,
    username: userInfo.preferred_username ?? null,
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

export async function setSessionCookie(session: SessionData): Promise<void> {
  const cookieStore = await cookies();
  cookieStore.set(
    SESSION_COOKIE,
    JSON.stringify(session),
    sessionCookieOptions(),
  );
}

export async function clearSessionCookie(): Promise<void> {
  const cookieStore = await cookies();
  cookieStore.delete(SESSION_COOKIE);
}
