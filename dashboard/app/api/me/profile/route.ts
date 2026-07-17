import { NextResponse } from "next/server";

import {
  getManagedUser,
  isKeycloakConnectivityError,
  refreshAccessToken,
  updateManagedUser,
} from "@/lib/keycloak";
import {
  buildSession,
  getCurrentUser,
  getSession,
  setSessionCookie,
} from "@/lib/session";

async function refreshSessionCookie(): Promise<void> {
  const session = await getSession();
  if (!session?.refreshToken) {
    return;
  }
  try {
    const tokens = await refreshAccessToken(
      session.refreshToken,
      session.realm,
    );
    await setSessionCookie(
      buildSession(tokens, {
        rememberMe: session.rememberMe,
        realm: session.realm,
      }),
    );
  } catch {
    // Profile was saved; claims update on the next natural token refresh.
  }
}

export async function GET() {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
  if (!user.realm) {
    return NextResponse.json(
      { error: "Session realm is missing" },
      { status: 400 },
    );
  }

  try {
    const profile = await getManagedUser(user.realm, user.sub);
    return NextResponse.json({
      profile: {
        id: profile.id,
        username: profile.username,
        email: profile.email,
        firstName: profile.firstName,
        lastName: profile.lastName,
        enabled: profile.enabled,
        pilotCase: profile.pilotCase,
        roles: profile.roles,
      },
    });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Could not load profile";
    const status = isKeycloakConnectivityError(message)
      ? 503
      : message === "User not found"
        ? 404
        : 400;
    return NextResponse.json({ error: message }, { status });
  }
}

export async function PATCH(request: Request) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
  if (!user.realm) {
    return NextResponse.json(
      { error: "Session realm is missing" },
      { status: 400 },
    );
  }

  const body = (await request.json()) as {
    email?: string;
    firstName?: string;
    lastName?: string;
  };

  const email = body.email?.trim().toLowerCase();
  if (!email) {
    return NextResponse.json({ error: "Email is required" }, { status: 400 });
  }

  try {
    const profile = await updateManagedUser(user.realm, user.sub, {
      email,
      firstName: body.firstName?.trim() ?? "",
      lastName: body.lastName?.trim() ?? "",
    });
    await refreshSessionCookie();
    return NextResponse.json({
      profile: {
        id: profile.id,
        username: profile.username,
        email: profile.email,
        firstName: profile.firstName,
        lastName: profile.lastName,
        enabled: profile.enabled,
        pilotCase: profile.pilotCase,
        roles: profile.roles,
      },
    });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Could not update profile";
    const status = isKeycloakConnectivityError(message) ? 503 : 400;
    return NextResponse.json({ error: message }, { status });
  }
}
