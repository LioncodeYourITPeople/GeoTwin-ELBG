import { NextResponse } from "next/server";

import {
  isKeycloakConnectivityError,
  loginWithPasswordAcrossRealms,
} from "@/lib/keycloak";
import { buildSession, sessionCookieOptions, SESSION_COOKIE } from "@/lib/session";

export async function POST(request: Request) {
  const body = (await request.json()) as {
    username?: string;
    password?: string;
    rememberMe?: boolean;
  };

  const username = body.username?.trim();
  const password = body.password;
  const rememberMe = body.rememberMe === true;

  if (!username || !password) {
    return NextResponse.json(
      { error: "Email or username and password are required" },
      { status: 400 },
    );
  }

  try {
    const { tokens, realm } = await loginWithPasswordAcrossRealms(
      username,
      password,
    );
    const session = buildSession(tokens, { rememberMe, realm });
    const response = NextResponse.json({ ok: true });
    response.cookies.set(
      SESSION_COOKIE,
      JSON.stringify(session),
      sessionCookieOptions(rememberMe),
    );
    return response;
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Unable to sign in";
    const status = isKeycloakConnectivityError(message) ? 503 : 401;
    return NextResponse.json({ error: message }, { status });
  }
}
