import { NextResponse } from "next/server";

import {
  adminApiErrorResponse,
  isAuthUser,
  requireAdminApiUser,
} from "@/lib/admin-api";
import { setManagedUserPassword } from "@/lib/keycloak";
import { isPilotRealm, normalizePilotRealm } from "@/lib/pilots";

type RouteContext = {
  params: Promise<{ id: string }>;
};

export async function PUT(request: Request, context: RouteContext) {
  const auth = await requireAdminApiUser();
  if (!isAuthUser(auth)) {
    return auth;
  }

  const { id } = await context.params;
  const body = (await request.json()) as {
    password?: string;
    temporary?: boolean;
    realm?: string;
  };

  const url = new URL(request.url);
  const realmRaw = body.realm?.trim() || url.searchParams.get("realm");
  if (!isPilotRealm(realmRaw)) {
    return NextResponse.json(
      { error: "Valid realm is required" },
      { status: 400 },
    );
  }

  const password = body.password;
  if (!password || password.length < 8) {
    return NextResponse.json(
      { error: "Password must be at least 8 characters" },
      { status: 400 },
    );
  }

  try {
    await setManagedUserPassword(
      normalizePilotRealm(realmRaw),
      id,
      password,
      body.temporary ?? false,
    );
    return NextResponse.json({ ok: true });
  } catch (error) {
    return adminApiErrorResponse(error);
  }
}
