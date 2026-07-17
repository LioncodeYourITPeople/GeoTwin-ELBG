import { NextResponse } from "next/server";

import {
  adminApiErrorResponse,
  isAuthUser,
  requireAdminApiUser,
} from "@/lib/admin-api";
import {
  createManagedUser,
  listManagedUsers,
} from "@/lib/keycloak";
import {
  filterManageableRoles,
  isGeotwinManageableRole,
} from "@/lib/geotwin-roles";
import { isPilotRealm, normalizePilotRealm } from "@/lib/pilots";

export async function GET(request: Request) {
  const auth = await requireAdminApiUser();
  if (!isAuthUser(auth)) {
    return auth;
  }

  const url = new URL(request.url);
  const realmRaw = url.searchParams.get("realm");
  if (!isPilotRealm(realmRaw)) {
    return NextResponse.json(
      { error: "Valid realm query parameter is required" },
      { status: 400 },
    );
  }

  const search = url.searchParams.get("search") ?? undefined;
  const first = Number(url.searchParams.get("first") ?? "0");
  const max = Number(url.searchParams.get("max") ?? "50");

  try {
    const users = await listManagedUsers(normalizePilotRealm(realmRaw), {
      search,
      first: Number.isFinite(first) ? Math.max(0, first) : 0,
      max: Number.isFinite(max) ? Math.min(100, Math.max(1, max)) : 50,
    });
    return NextResponse.json({ users, realm: normalizePilotRealm(realmRaw) });
  } catch (error) {
    return adminApiErrorResponse(error);
  }
}

export async function POST(request: Request) {
  const auth = await requireAdminApiUser();
  if (!isAuthUser(auth)) {
    return auth;
  }

  const body = (await request.json()) as {
    email?: string;
    username?: string;
    password?: string;
    firstName?: string;
    lastName?: string;
    realm?: string;
    enabled?: boolean;
    roles?: string[];
    pilotCase?: string;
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
      { error: "Select a valid pilot realm" },
      { status: 400 },
    );
  }
  if (password.length < 8) {
    return NextResponse.json(
      { error: "Password must be at least 8 characters" },
      { status: 400 },
    );
  }

  const roles =
    body.roles === undefined
      ? undefined
      : filterManageableRoles(body.roles);
  if (
    body.roles !== undefined &&
    body.roles.some((role) => !isGeotwinManageableRole(role))
  ) {
    return NextResponse.json(
      { error: "One or more roles are invalid" },
      { status: 400 },
    );
  }

  try {
    const user = await createManagedUser({
      email,
      username,
      password,
      firstName: body.firstName?.trim(),
      lastName: body.lastName?.trim(),
      realm: normalizePilotRealm(realmRaw),
      enabled: body.enabled ?? true,
      roles,
      pilotCase: body.pilotCase,
    });
    return NextResponse.json({ user }, { status: 201 });
  } catch (error) {
    return adminApiErrorResponse(error);
  }
}
