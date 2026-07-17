import type { DashboardProfile } from "@/lib/analytics-types";
import {
  GEOTWIN_MANAGEABLE_ROLES,
} from "@/lib/geotwin-roles";

const ROLE_ADMIN = "admin";
const ROLE_MUNICIPAL = "municipal-employee";
const ROLE_RESEARCHER = "researcher";

export { GEOTWIN_MANAGEABLE_ROLES, ROLE_ADMIN };

export function getDashboardProfile(roles: string[]): DashboardProfile {
  if (roles.includes(ROLE_ADMIN)) {
    return "admin";
  }
  if (roles.includes(ROLE_MUNICIPAL)) {
    return "municipal";
  }
  if (roles.includes(ROLE_RESEARCHER)) {
    return "research";
  }
  return "research";
}

export function profileTitle(profile: DashboardProfile): string {
  switch (profile) {
    case "admin":
      return "Platform analytics";
    case "municipal":
      return "Municipal dashboard";
    case "research":
      return "Regional analytics";
  }
}

export function profileDescription(profile: DashboardProfile): string {
  switch (profile) {
    case "admin":
      return "Full platform KPIs, regional comparisons, and operational health for administrators.";
    case "municipal":
      return "Environmental indicators, trends, and KPIs for your pilot municipality.";
    case "research":
      return "Analytics and scientific validation for your home pilot municipality.";
  }
}

export function accountTypeLabel(profile: DashboardProfile): string {
  switch (profile) {
    case "admin":
      return "Administrator";
    case "municipal":
      return "Municipal employee";
    case "research":
      return "Researcher";
  }
}

export function canExportAnalytics(roles: string[]): boolean {
  return roles.some((role) =>
    [ROLE_ADMIN, ROLE_MUNICIPAL, ROLE_RESEARCHER].includes(role),
  );
}

export function userIsAdmin(roles: string[]): boolean {
  return roles.includes(ROLE_ADMIN);
}

export const PROFILE_TKEYS: Record<DashboardProfile, string> = {
  admin: "admin_title",
  municipal: "municipal_title",
  research: "research_title",
};

export const PROFILE_DESC_TKEYS: Record<DashboardProfile, string> = {
  admin: "admin_desc",
  municipal: "municipal_desc",
  research: "research_desc",
};

export const ACCOUNT_TYPE_TKEYS: Record<DashboardProfile, string> = {
  admin: "account_admin",
  municipal: "account_municipal",
  research: "account_research",
};
