export const USER_MANUAL_LOCALES = ["en", "el"] as const;

export type UserManualLocale = (typeof USER_MANUAL_LOCALES)[number];

export type UserManualEntry = {
  slug: string;
  title: string;
  filename: string;
};

/**
 * Map UI locale → available markdown manuals under docs/user-manuals/.
 * Bulgarian (`bg`) and any other unsupported locale fall back to English until
 * `docs/user-manuals/bg/` is added.
 */
export function normalizeUserManualLocale(locale: string): UserManualLocale {
  if (locale === "el") {
    return "el";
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
