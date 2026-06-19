import { NextResponse } from "next/server";

import { isKeycloakConnectivityError, loginWithPassword } from "@/lib/keycloak";
import { buildSession, sessionCookieOptions, SESSION_COOKIE } from "@/lib/session";

export async function POST(request: Request) {
  const body = (await request.json()) as {
    username?: string;
    password?: string;
  };

  const username = body.username?.trim();
  const password = body.password;

  if (!username || !password) {
    return NextResponse.json(
      { error: "Email or username and password are required" },
      { status: 400 },
    );
  }

  try {
    const tokens = await loginWithPassword(username, password);
    const session = buildSession(tokens);
    const response = NextResponse.json({ ok: true });
    response.cookies.set(
      SESSION_COOKIE,
      JSON.stringify(session),
      sessionCookieOptions(),
    );
    return response;
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Unable to sign in";
    const status = isKeycloakConnectivityError(message) ? 503 : 401;
    return NextResponse.json({ error: message }, { status });
  }
}
