import { NextResponse } from "next/server";

import { loginWithPassword, registerUser, isKeycloakConnectivityError } from "@/lib/keycloak";
import { isPilotRealm, normalizePilotRealm } from "@/lib/pilots";
import { buildSession, sessionCookieOptions, SESSION_COOKIE } from "@/lib/session";

export async function POST(request: Request) {
  const body = (await request.json()) as {
    email?: string;
    username?: string;
    password?: string;
    firstName?: string;
    lastName?: string;
    realm?: string;
  };

  const email = body.email?.trim().toLowerCase();
  const username = (body.username?.trim() || email)?.toLowerCase();
  const password = body.password;
  const realmRaw = body.realm?.trim();

  if (!email || !username || !password) {
    return NextResponse.json(
      { error: "Email, username, and password are required" },
      { status: 400 },
    );
  }

  if (!isPilotRealm(realmRaw)) {
    return NextResponse.json(
      { error: "Select a pilot municipality (Nestos or Sandanski)" },
      { status: 400 },
    );
  }

  const realm = normalizePilotRealm(realmRaw);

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
      realm,
    });

    const tokens = await loginWithPassword(username, password, realm);
    const session = buildSession(tokens, { realm });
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
