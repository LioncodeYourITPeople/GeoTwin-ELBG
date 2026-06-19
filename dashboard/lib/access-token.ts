import type { AuthUser } from "@/lib/session";

type AccessTokenClaims = {
  sub?: string;
  email?: string;
  name?: string;
  preferred_username?: string;
};

export function userFromAccessToken(accessToken: string): AuthUser | null {
  const parts = accessToken.split(".");
  if (parts.length < 2) {
    return null;
  }

  try {
    const payload = JSON.parse(
      Buffer.from(parts[1], "base64url").toString("utf8"),
    ) as AccessTokenClaims;

    if (!payload.sub) {
      return null;
    }

    return {
      sub: String(payload.sub),
      email: payload.email ?? null,
      name: payload.name ?? null,
      username: payload.preferred_username ?? null,
    };
  } catch {
    return null;
  }
}
