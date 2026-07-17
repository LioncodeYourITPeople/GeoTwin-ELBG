import { NextResponse } from "next/server";

import {
  adminApiErrorResponse,
  isAuthUser,
  requireAdminApiUser,
} from "@/lib/admin-api";
import {
  deleteManagedUser,
  getManagedUser,
  updateManagedUser,
} from "@/lib/keycloak";
import {
  filterManageableRoles,
  isGeotwinManageableRole,
} from "@/lib/geotwin-roles";
import { isPilotRealm, normalizePilotRealm } from "@/lib/pilots";
import { ROLE_ADMIN } from "@/lib/roles";

type RouteContext = {
  params: Promise<{ id: string }>;
};

function resolveRealm(request: Request, bodyRealm?: string): string | null {
  const url = new URL(request.url);
  const fromQuery = url.searchParams.get("realm");
  const candidate = bodyRealm?.trim() || fromQuery;
  if (!isPilotRealm(candidate)) {
    return null;
  }
  return normalizePilotRealm(candidate);
}

export async function GET(request: Request, context: RouteContext) {
  const auth = await requireAdminApiUser();
  if (!isAuthUser(auth)) {
    return auth;
  }

  const { id } = await context.params;
  const realm = resolveRealm(request);
  if (!realm) {
    return NextResponse.json(
      { error: "Valid realm query parameter is required" },
      { status: 400 },
    );
  }

  try {
    const user = await getManagedUser(realm, id);
    return NextResponse.json({ user, realm });
  } catch (error) {
    return adminApiErrorResponse(error);
  }
}

export async function PATCH(request: Request, context: RouteContext) {
  const auth = await requireAdminApiUser();
  if (!isAuthUser(auth)) {
    return auth;
  }

  const { id } = await context.params;
  const body = (await request.json()) as {
    email?: string;
    firstName?: string;
    lastName?: string;
    enabled?: boolean;
    pilotCase?: string;
    roles?: string[];
    realm?: string;
  };

  const realm = resolveRealm(request, body.realm);
  if (!realm) {
    return NextResponse.json(
      { error: "Valid realm is required" },
      { status: 400 },
    );
  }

  const isSelf = id === auth.sub;

  if (isSelf && body.enabled === false) {
    return NextResponse.json(
      { error: "You cannot disable your own account" },
      { status: 400 },
    );
  }

  if (body.roles !== undefined) {
    if (body.roles.some((role) => !isGeotwinManageableRole(role))) {
      return NextResponse.json(
        { error: "One or more roles are invalid" },
        { status: 400 },
      );
    }
    const nextRoles = filterManageableRoles(body.roles);
    if (isSelf && !nextRoles.includes(ROLE_ADMIN)) {
      return NextResponse.json(
        { error: "You cannot remove your own admin role" },
        { status: 400 },
      );
    }
  }

  try {
    const user = await updateManagedUser(realm, id, {
      email: body.email?.trim().toLowerCase(),
      firstName: body.firstName?.trim(),
      lastName: body.lastName?.trim(),
      enabled: body.enabled,
      pilotCase: body.pilotCase,
      roles: body.roles !== undefined ? filterManageableRoles(body.roles) : undefined,
    });
    return NextResponse.json({ user, realm });
  } catch (error) {
    return adminApiErrorResponse(error);
  }
}

export async function DELETE(request: Request, context: RouteContext) {
  const auth = await requireAdminApiUser();
  if (!isAuthUser(auth)) {
    return auth;
  }

  const { id } = await context.params;
  const realm = resolveRealm(request);
  if (!realm) {
    return NextResponse.json(
      { error: "Valid realm query parameter is required" },
      { status: 400 },
    );
  }

  if (id === auth.sub) {
    return NextResponse.json(
      { error: "You cannot delete your own account" },
      { status: 400 },
    );
  }

  try {
    await deleteManagedUser(realm, id);
    return NextResponse.json({ ok: true });
  } catch (error) {
    return adminApiErrorResponse(error);
  }
}
