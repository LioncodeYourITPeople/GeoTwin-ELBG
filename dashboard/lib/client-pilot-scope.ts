import { getDashboardProfile } from "@/lib/roles";
import type { AuthUser } from "@/lib/session";
import {
  PILOT_REALMS,
  isPilotRealm,
  normalizePilotRealm,
  type PilotRealm,
} from "@/lib/pilots";

/** Client-side pilot scope mirroring auth.pilot_scope (without ODRL grants). */
export function clientAllowedPilots(user: AuthUser | null | undefined): PilotRealm[] {
  if (!user) {
    return [...PILOT_REALMS];
  }
  const profile = getDashboardProfile(user.roles);
  if (profile === "admin") {
    return [...PILOT_REALMS];
  }
  const home = user.pilotCase ?? user.realm;
  if (home && isPilotRealm(home)) {
    return [normalizePilotRealm(home)];
  }
  return ["nestos"];
}
