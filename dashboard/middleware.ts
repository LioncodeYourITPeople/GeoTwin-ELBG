import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

import type { Locale } from "@/i18n/routing";
import { refreshAccessToken } from "@/lib/keycloak-token";
import {
  getKeycloakPublicConfig,
  keycloakConfigForRealm,
} from "@/lib/keycloak-config";
import {
  LOCALE_COOKIE,
  LOCALE_COOKIE_OPTIONS,
  LOCALE_HEADER,
  resolveLocale,
} from "@/lib/locale-config";
import {
  buildSession,
  cookieOptionsForSession,
  isSessionExpired,
  parseSessionCookie,
  REFRESHED_SESSION_HEADER,
  SESSION_COOKIE,
  shouldRefreshSession,
} from "@/lib/session-core";

const PUBLIC_PATHS = ["/login", "/signup", "/forgot-password"];

function isPublicPath(pathname: string): boolean {
  return (
    PUBLIC_PATHS.includes(pathname) ||
    pathname.startsWith("/api/auth/") ||
    pathname.startsWith("/api/open/") ||
    pathname.startsWith("/_next/") ||
    pathname === "/favicon.ico"
  );
}

function isApiPath(pathname: string): boolean {
  return pathname.startsWith("/api/");
}

/** Flight/RSC follow-up requests must not receive Set-Cookie or Next.js re-renders in a loop. */
function isRscRequest(request: NextRequest): boolean {
  return (
    request.headers.get("RSC") === "1" ||
    request.headers.get("Next-Router-Prefetch") === "1" ||
    request.headers.has("Next-Router-State-Tree")
  );
}

function unauthorizedApiResponse(): NextResponse {
  return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
}

function resolveRequestLocale(request: NextRequest): Locale {
  return resolveLocale(
    request.cookies.get(LOCALE_COOKIE)?.value,
    request.headers.get("accept-language"),
  );
}

function syncLocaleCookie(
  request: NextRequest,
  response: NextResponse,
  locale: Locale,
): NextResponse {
  if (isRscRequest(request)) {
    return response;
  }

  const cookieLocale = request.cookies.get(LOCALE_COOKIE)?.value;
  if (cookieLocale !== locale) {
    response.cookies.set(LOCALE_COOKIE, locale, LOCALE_COOKIE_OPTIONS);
  }
  return response;
}

function continueWithLocale(request: NextRequest, locale: Locale): NextResponse {
  const requestHeaders = new Headers(request.headers);
  requestHeaders.set(LOCALE_HEADER, locale);
  const response = NextResponse.next({
    request: { headers: requestHeaders },
  });
  return syncLocaleCookie(request, response, locale);
}

function authFailureResponse(
  request: NextRequest,
  pathname: string,
): NextResponse {
  const locale = resolveRequestLocale(request);
  if (isApiPath(pathname)) {
    return syncLocaleCookie(request, unauthorizedApiResponse(), locale);
  }
  return loginRedirect(request, pathname, locale);
}

function loginRedirect(
  request: NextRequest,
  pathname: string,
  locale: Locale,
): NextResponse {
  const loginUrl = new URL("/login", request.url);
  loginUrl.searchParams.set("next", pathname);
  const response = NextResponse.redirect(loginUrl);
  response.cookies.delete(SESSION_COOKIE);
  return syncLocaleCookie(request, response, locale);
}

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const locale = resolveRequestLocale(request);
  const raw = request.cookies.get(SESSION_COOKIE)?.value;
  const session = raw ? parseSessionCookie(raw) : null;

  if (isPublicPath(pathname)) {
    return continueWithLocale(request, locale);
  }

  if (!session) {
    return authFailureResponse(request, pathname);
  }

  if (shouldRefreshSession(session)) {
    try {
      const tokens = await refreshAccessToken(
        session.refreshToken!,
        keycloakConfigForRealm(
          session.realm ?? getKeycloakPublicConfig().realm,
        ),
      );
      const refreshed = buildSession(tokens, {
        rememberMe: session.rememberMe ?? true,
        realm: session.realm,
      });
      const requestHeaders = new Headers(request.headers);
      requestHeaders.set(LOCALE_HEADER, locale);
      requestHeaders.set(REFRESHED_SESSION_HEADER, JSON.stringify(refreshed));
      const response = NextResponse.next({
        request: { headers: requestHeaders },
      });
      if (!isRscRequest(request)) {
        response.cookies.set(
          SESSION_COOKIE,
          JSON.stringify(refreshed),
          cookieOptionsForSession(refreshed),
        );
      }
      return syncLocaleCookie(request, response, locale);
    } catch {
      return authFailureResponse(request, pathname);
    }
  }

  if (isSessionExpired(session)) {
    return authFailureResponse(request, pathname);
  }

  return continueWithLocale(request, locale);
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
