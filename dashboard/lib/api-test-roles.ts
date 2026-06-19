import type { ApiTestRole } from "@/lib/api-test-types";

const ROLE_ADMIN = "admin";
const ROLE_OPERATOR = "municipal-employee";

export function roleRank(role: ApiTestRole): number {
  switch (role) {
    case "admin":
      return 3;
    case "operator":
      return 2;
    default:
      return 1;
  }
}

export function userHasMinRole(
  userRoles: string[],
  minRole: ApiTestRole,
): boolean {
  const required = roleRank(minRole);
  const effectiveRoles: ApiTestRole[] = ["authenticated"];

  if (userRoles.includes(ROLE_OPERATOR)) {
    effectiveRoles.push("operator");
  }
  if (userRoles.includes(ROLE_ADMIN)) {
    effectiveRoles.push("operator", "admin");
  }

  return effectiveRoles.some((role) => roleRank(role) >= required);
}

export function roleLabel(minRole: ApiTestRole): string {
  switch (minRole) {
    case "admin":
      return "admin";
    case "operator":
      return "municipal-employee";
    default:
      return "researcher+";
  }
}
