/** GeoTwin realm roles assignable via admin user management (mirrors auth/keycloak_roles.py). */

export const GEOTWIN_MANAGEABLE_ROLES = [
  "admin",
  "municipal-employee",
  "researcher",
] as const;

export type GeotwinManageableRole = (typeof GEOTWIN_MANAGEABLE_ROLES)[number];

/** Default role assigned on self-registration and admin create when none specified. */
export const DEFAULT_GEOTWIN_ROLE: GeotwinManageableRole = "municipal-employee";

export function isGeotwinManageableRole(
  value: string,
): value is GeotwinManageableRole {
  return (GEOTWIN_MANAGEABLE_ROLES as readonly string[]).includes(value);
}

export function filterManageableRoles(roles: string[]): GeotwinManageableRole[] {
  return roles.filter(isGeotwinManageableRole);
}
