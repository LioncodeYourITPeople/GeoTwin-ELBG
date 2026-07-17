import { NextResponse } from "next/server";

import {
  isKeycloakConnectivityError,
  loginWithPassword,
  setManagedUserPassword,
} from "@/lib/keycloak";
import { getCurrentUser } from "@/lib/session";

export async function PUT(request: Request) {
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
    currentPassword?: string;
    newPassword?: string;
  };

  const currentPassword = body.currentPassword;
  const newPassword = body.newPassword;

  if (!currentPassword || !newPassword) {
    return NextResponse.json(
      { error: "Current and new passwords are required" },
      { status: 400 },
    );
  }
  if (newPassword.length < 8) {
    return NextResponse.json(
      { error: "New password must be at least 8 characters" },
      { status: 400 },
    );
  }

  const loginId = user.username ?? user.email;
  if (!loginId) {
    return NextResponse.json(
      { error: "Could not verify your account" },
      { status: 400 },
    );
  }

  try {
    await loginWithPassword(loginId, currentPassword, user.realm);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Invalid password";
    if (isKeycloakConnectivityError(message)) {
      return NextResponse.json({ error: message }, { status: 503 });
    }
    return NextResponse.json(
      { error: "Current password is incorrect" },
      { status: 400 },
    );
  }

  try {
    await setManagedUserPassword(user.realm, user.sub, newPassword, false);
    return NextResponse.json({ ok: true });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Could not change password";
    const status = isKeycloakConnectivityError(message) ? 503 : 400;
    return NextResponse.json({ error: message }, { status });
  }
}
