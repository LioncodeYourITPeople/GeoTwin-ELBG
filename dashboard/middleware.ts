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

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const raw = request.cookies.get(SESSION_COOKIE)?.value;
  const session = raw ? parseSessionCookie(raw) : null;

  if (isPublicPath(pathname)) {
    return NextResponse.next();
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
      const response = NextResponse.next();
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

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
