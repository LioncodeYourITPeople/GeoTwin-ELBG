import { NextResponse } from "next/server";

import {
  isKeycloakConnectivityError,
  requestPasswordReset,
} from "@/lib/keycloak";
import { isPilotRealm, normalizePilotRealm } from "@/lib/pilots";

function loginRedirectUri(request: Request): string {
  const origin = request.headers.get("origin");
  if (origin) {
    return `${origin.replace(/\/$/, "")}/login`;
  }

  const host = request.headers.get("x-forwarded-host") ?? request.headers.get("host");
  const protocol = request.headers.get("x-forwarded-proto") ?? "http";
  if (host) {
    return `${protocol}://${host}/login`;
  }

  return "http://localhost:3000/login";
}

export async function POST(request: Request) {
  const body = (await request.json()) as {
    identifier?: string;
    realm?: string;
  };
  const identifier = body.identifier?.trim();
  const realmRaw = body.realm?.trim();

  if (!identifier) {
    return NextResponse.json(
      { error: "Email or username is required" },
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

  try {
    await requestPasswordReset(identifier, loginRedirectUri(request), realm);
    return NextResponse.json({
      ok: true,
      message:
        "If an account exists for that email or username, password reset instructions have been sent.",
    });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Unable to request password reset";
    const status = isKeycloakConnectivityError(message) ? 503 : 500;
    return NextResponse.json({ error: message }, { status });
  }
}
