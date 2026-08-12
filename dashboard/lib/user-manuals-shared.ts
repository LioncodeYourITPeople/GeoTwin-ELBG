import type { ApiTestRole } from "@/lib/api-test-types";
import { userHasMinRole } from "@/lib/api-test-roles";

export const USER_MANUAL_LOCALES = ["en", "el", "bg"] as const;

export type UserManualLocale = (typeof USER_MANUAL_LOCALES)[number];

export type UserManualMinRole = ApiTestRole;

export type UserManualEntry = {
  slug: string;
  title: string;
  filename: string;
  /** When set, only users who meet this role can see or open the guide. */
  minRole?: UserManualMinRole;
};

const MANUAL_MIN_ROLES = new Set<UserManualMinRole>([
  "authenticated",
  "operator",
  "admin",
]);

/**
 * Parse optional YAML-like frontmatter (`---` … `---`) from a manual.
 * Only `minRole` is recognized today.
 */
export function parseManualFrontmatter(content: string): {
  body: string;
  minRole?: UserManualMinRole;
} {
  const normalized = content.replace(/^\uFEFF/, "");
  if (!normalized.startsWith("---")) {
    return { body: content };
  }

  const end = normalized.indexOf("\n---", 3);
  if (end === -1) {
    return { body: content };
  }

  const rawMatter = normalized.slice(3, end).trim();
  const body = normalized.slice(end + 4).replace(/^\r?\n/, "");
  let minRole: UserManualMinRole | undefined;

  for (const line of rawMatter.split("\n")) {
    const match = /^\s*minRole\s*:\s*(.+?)\s*$/i.exec(line);
    if (!match) {
      continue;
    }
    const value = match[1].replace(/^["']|["']$/g, "").trim().toLowerCase();
    if (MANUAL_MIN_ROLES.has(value as UserManualMinRole)) {
      minRole = value as UserManualMinRole;
    }
  }

  return { body, minRole };
}

export function userCanAccessManual(
  entry: Pick<UserManualEntry, "minRole">,
  userRoles: string[],
): boolean {
  if (!entry.minRole || entry.minRole === "authenticated") {
    return true;
  }
  return userHasMinRole(userRoles, entry.minRole);
}

/**
 * Map UI locale → markdown manuals under docs/user-manuals/{locale}/.
 * Unsupported locales fall back to English.
 */
export function normalizeUserManualLocale(locale: string): UserManualLocale {
  if (locale === "el" || locale === "bg") {
    return locale;
  }
  return "en";
}

export function titleFromMarkdown(content: string, fallback: string): string {
  for (const line of content.split("\n")) {
    if (line.startsWith("# ") || line.startsWith("#\t")) {
      return line.replace(/^#\s*/, "").trim();
    }
  }
  return fallback
    .replace(/[-_]/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export function manualHref(slug: string): string {
  return slug.toLowerCase() === "readme" ? "/help" : `/help/${slug.toLowerCase()}`;
}

export function rewriteManualHref(href: string): string {
  if (
    href.startsWith("http://") ||
    href.startsWith("https://") ||
    href.startsWith("mailto:") ||
    href.startsWith("#") ||
    href.startsWith("//")
  ) {
    return href;
  }

  const withoutMd = href.replace(/\.md(?=#|$)/i, "").replace(/^\.\//, "");
  const slug = withoutMd.split("/").pop()?.toLowerCase() ?? "";
  if (!slug) {
    return "/help";
  }
  return manualHref(slug);
}

/** Remove the first top-level heading so index pages can use PageHeader for the title. */
export function stripLeadingHeading(content: string): string {
  const lines = content.split("\n");
  const firstHeading = lines.findIndex(
    (line) => line.startsWith("# ") || line.startsWith("#\t"),
  );
  if (firstHeading === -1) {
    return content;
  }
  return lines
    .slice(firstHeading + 1)
    .join("\n")
    .replace(/^\s+/, "");
}
