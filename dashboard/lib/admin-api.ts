import "server-only";

import { NextResponse } from "next/server";

import { userIsAdmin } from "@/lib/roles";
import { getCurrentUser, type AuthUser } from "@/lib/session";
import { isKeycloakConnectivityError } from "@/lib/keycloak";

export async function requireAdminApiUser(): Promise<
  AuthUser | NextResponse
> {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
  if (!userIsAdmin(user.roles)) {
    return NextResponse.json({ error: "Forbidden" }, { status: 403 });
  }
  return user;
}

export function isAuthUser(
  value: AuthUser | NextResponse,
): value is AuthUser {
  return !(value instanceof NextResponse);
}

export function adminApiErrorResponse(error: unknown): NextResponse {
  const message = error instanceof Error ? error.message : "Request failed";
  if (isKeycloakConnectivityError(message)) {
    return NextResponse.json({ error: message }, { status: 503 });
  }
  if (message === "User not found") {
    return NextResponse.json({ error: message }, { status: 404 });
  }
  if (
    message.includes("already exists") ||
    message.includes("not found") ||
    message.includes("password") ||
    message.includes("required")
  ) {
    return NextResponse.json({ error: message }, { status: 400 });
  }
  return NextResponse.json({ error: message }, { status: 400 });
}
