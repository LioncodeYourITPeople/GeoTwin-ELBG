import "server-only";

import { cookies } from "next/headers";

import type { KeycloakUserInfo } from "@/lib/keycloak";
import { fetchUserInfo } from "@/lib/keycloak";
import { refreshAccessToken } from "@/lib/keycloak-token";
import { pilotCaseFromAccessToken, rolesFromAccessToken, userFromAccessToken } from "@/lib/access-token";
import {
  buildSession,
  cookieOptionsForSession,
  isSessionExpired,
  parseSessionCookie,
  SESSION_COOKIE,
  shouldRefreshSession,
  type SessionData,
} from "@/lib/session-core";

export {
  SESSION_COOKIE,
  buildSession,
  sessionCookieOptions,
  type SessionData,
} from "@/lib/session-core";

export type AuthUser = {
  sub: string;
  email: string | null;
  name: string | null;
  username: string | null;
  roles: string[];
  pilotCase: string | null;
};

async function refreshSession(session: SessionData): Promise<SessionData | null> {
  if (!session.refreshToken) {
    return isSessionExpired(session) ? null : session;
  }

  try {
    const tokens = await refreshAccessToken(session.refreshToken);
    const refreshed = buildSession(tokens, {
      rememberMe: session.rememberMe ?? true,
    });
    await setSessionCookie(refreshed);
    return refreshed;
  } catch {
    await clearSessionCookie();
    return null;
  }
}

export async function getSession(): Promise<SessionData | null> {
  const cookieStore = await cookies();
  const raw = cookieStore.get(SESSION_COOKIE)?.value;
  if (!raw) {
    return null;
  }

  const session = parseSessionCookie(raw);
  if (!session) {
    return null;
  }

  if (shouldRefreshSession(session)) {
    return refreshSession(session);
  }

  if (isSessionExpired(session)) {
    return null;
  }

  return session;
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
    roles: [],
    pilotCase: null,
  };
}

export async function setSessionCookie(session: SessionData): Promise<void> {
  const cookieStore = await cookies();
  cookieStore.set(
    SESSION_COOKIE,
    JSON.stringify(session),
    cookieOptionsForSession(session),
  );
}

export async function clearSessionCookie(): Promise<void> {
  const cookieStore = await cookies();
  cookieStore.delete(SESSION_COOKIE);
}
