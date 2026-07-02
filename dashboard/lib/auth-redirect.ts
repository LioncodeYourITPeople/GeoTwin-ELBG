const DEFAULT_POST_AUTH_PATH = "/";

const AUTH_LOOP_PATHS = new Set([
  "/login",
  "/signup",
  "/forgot-password",
]);

/** Resolve a safe in-app path after login/signup (blocks open redirects). */
export function resolvePostAuthRedirect(
  next: string | null | undefined,
): string {
  if (!next) {
    return DEFAULT_POST_AUTH_PATH;
  }

  const trimmed = next.trim();
  if (!trimmed.startsWith("/") || trimmed.startsWith("//")) {
    return DEFAULT_POST_AUTH_PATH;
  }
  if (trimmed.includes("://")) {
    return DEFAULT_POST_AUTH_PATH;
  }

  const pathOnly = trimmed.split("?")[0]?.split("#")[0] ?? trimmed;
  if (AUTH_LOOP_PATHS.has(pathOnly)) {
    return DEFAULT_POST_AUTH_PATH;
  }

  return trimmed;
}
