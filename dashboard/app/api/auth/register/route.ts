import { NextResponse } from "next/server";

import { loginWithPassword, registerUser, isKeycloakConnectivityError } from "@/lib/keycloak";
import { buildSession, sessionCookieOptions, SESSION_COOKIE } from "@/lib/session";

export async function POST(request: Request) {
  const body = (await request.json()) as {
    email?: string;
    username?: string;
    password?: string;
    firstName?: string;
    lastName?: string;
  };

  const email = body.email?.trim().toLowerCase();
  const username = (body.username?.trim() || email)?.toLowerCase();
  const password = body.password;

  if (!email || !username || !password) {
    return NextResponse.json(
      { error: "Email, username, and password are required" },
      { status: 400 },
    );
  }

  if (password.length < 8) {
    return NextResponse.json(
      { error: "Password must be at least 8 characters" },
      { status: 400 },
    );
  }

  try {
    await registerUser({
      email,
      username,
      password,
      firstName: body.firstName?.trim(),
      lastName: body.lastName?.trim(),
    });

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
      error instanceof Error ? error.message : "Unable to create account";
    const status = isKeycloakConnectivityError(message) ? 503 : 400;
    return NextResponse.json({ error: message }, { status });
  }
}
