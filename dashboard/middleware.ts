import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

import { refreshAccessToken } from "@/lib/keycloak-token";
import {
  buildSession,
  cookieOptionsForSession,
  isSessionExpired,
  parseSessionCookie,
  SESSION_COOKIE,
  shouldRefreshSession,
} from "@/lib/session-core";
import { routing } from "@/i18n/routing";

const PUBLIC_PATHS = ["/login", "/signup", "/forgot-password"];

function isPublicPath(pathname: string): boolean {
  return (
    PUBLIC_PATHS.includes(pathname) ||
    pathname.startsWith("/api/auth/") ||
    pathname.startsWith("/_next/") ||
    pathname === "/favicon.ico"
  );
}

function isApiPath(pathname: string): boolean {
  return pathname.startsWith("/api/");
}

function unauthorizedApiResponse(): NextResponse {
  return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
}

function authFailureResponse(
  request: NextRequest,
  pathname: string,
): NextResponse {
  if (isApiPath(pathname)) {
    return unauthorizedApiResponse();
  }
  return loginRedirect(request, pathname);
}

function loginRedirect(request: NextRequest, pathname: string): NextResponse {
  const loginUrl = new URL("/login", request.url);
  loginUrl.searchParams.set("next", pathname);
  const response = NextResponse.redirect(loginUrl);
  response.cookies.delete(SESSION_COOKIE);
  return response;
}

function getPreferredLocale(request: NextRequest): string {
  const cookieLocale = request.cookies.get("NEXT_LOCALE")?.value;
  if (cookieLocale && routing.locales.includes(cookieLocale as (typeof routing.locales)[number])) {
    return cookieLocale;
  }

  const acceptLanguage = request.headers.get("accept-language");
  if (acceptLanguage) {
    const preferred = acceptLanguage
      .split(",")
      .map((l) => l.split(";")[0].trim().split("-")[0])
      .find((l) => routing.locales.includes(l as (typeof routing.locales)[number]));
    if (preferred) return preferred;
  }

  return routing.defaultLocale;
}

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const raw = request.cookies.get(SESSION_COOKIE)?.value;
  const session = raw ? parseSessionCookie(raw) : null;

  const response = NextResponse.next();

  if (!request.cookies.get("NEXT_LOCALE")) {
    const locale = getPreferredLocale(request);
    response.cookies.set("NEXT_LOCALE", locale, {
      path: "/",
      maxAge: 60 * 60 * 24 * 365,
      sameSite: "lax",
    });
  }

  if (isPublicPath(pathname)) {
    return response;
  }

  if (!session) {
    return authFailureResponse(request, pathname);
  }

  if (shouldRefreshSession(session)) {
    try {
      const tokens = await refreshAccessToken(session.refreshToken!);
      const refreshed = buildSession(tokens, {
        rememberMe: session.rememberMe ?? true,
      });
      response.cookies.set(
        SESSION_COOKIE,
        JSON.stringify(refreshed),
        cookieOptionsForSession(refreshed),
      );
      return response;
    } catch {
      return authFailureResponse(request, pathname);
    }
  }

  if (isSessionExpired(session)) {
    return authFailureResponse(request, pathname);
  }

  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
