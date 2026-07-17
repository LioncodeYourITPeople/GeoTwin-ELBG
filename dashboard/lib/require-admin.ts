import "server-only";

import { redirect } from "next/navigation";

import { userIsAdmin } from "@/lib/roles";
import { getCurrentUser, type AuthUser } from "@/lib/session";

/** Require an authenticated admin; redirect others away from admin-only pages. */
export async function requireAdminUser(): Promise<AuthUser> {
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }
  if (!userIsAdmin(user.roles)) {
    redirect("/");
  }
  return user;
}
