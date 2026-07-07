import "server-only";

import { cookies, headers } from "next/headers";

import type { KeycloakUserInfo } from "@/lib/keycloak";
import { fetchUserInfo } from "@/lib/keycloak";
import { userFromAccessToken } from "@/lib/access-token";
import {
  cookieOptionsForSession,
  isSessionExpired,
  parseSessionCookie,
  REFRESHED_SESSION_HEADER,
  SESSION_COOKIE,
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

function sessionFromRefreshedHeader(raw: string | null): SessionData | null {
  if (!raw) {
    return null;
  }
  return parseSessionCookie(raw);
}

export async function getSession(): Promise<SessionData | null> {
  const refreshed = sessionFromRefreshedHeader(
    (await headers()).get(REFRESHED_SESSION_HEADER),
  );
  if (refreshed && !isSessionExpired(refreshed)) {
    return refreshed;
  }

  const cookieStore = await cookies();
  const raw = cookieStore.get(SESSION_COOKIE)?.value;
  if (!raw) {
    return null;
  }

  const session = parseSessionCookie(raw);
  if (!session || isSessionExpired(session)) {
    return null;
  }

  // Session refresh is handled in middleware. Do not mutate cookies here during
  // RSC render — that triggers repeated router refreshes and backend request loops.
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
