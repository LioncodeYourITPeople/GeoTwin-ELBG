import { access, readdir, readFile } from "node:fs/promises";
import path from "node:path";

import "server-only";

import {
  normalizeUserManualLocale,
  titleFromMarkdown,
  type UserManualEntry,
  type UserManualLocale,
} from "@/lib/user-manuals-shared";

export type { UserManualEntry, UserManualLocale } from "@/lib/user-manuals-shared";
export {
  manualHref,
  normalizeUserManualLocale,
  rewriteManualHref,
  stripLeadingHeading,
  USER_MANUAL_LOCALES,
} from "@/lib/user-manuals-shared";

const USER_MANUALS_ROOT = path.join(process.cwd(), "..", "docs", "user-manuals");

function slugFromFilename(filename: string): string {
  return filename.replace(/\.md$/i, "").toLowerCase();
}

function manualsDirForLocale(locale: UserManualLocale): string {
  return path.join(USER_MANUALS_ROOT, locale);
}

export function resolveUserManualPath(
  slug: string,
  locale: UserManualLocale,
): string {
  const normalized = slug.trim().toLowerCase();
  if (!normalized || normalized.includes("..") || normalized.includes("/")) {
    throw new Error("Invalid manual slug");
  }
  return path.join(manualsDirForLocale(locale), `${normalized}.md`);
}

async function findUserManualFilePath(
  slug: string,
  locale: UserManualLocale,
): Promise<string> {
  const normalized = slug.trim().toLowerCase();
  if (!normalized || normalized.includes("..") || normalized.includes("/")) {
    throw new Error("Invalid manual slug");
  }

  const dir = manualsDirForLocale(locale);
  const entries = await readdir(dir, { withFileTypes: true });
  const match = entries.find(
    (entry) =>
      entry.isFile() &&
      entry.name.toLowerCase().endsWith(".md") &&
      slugFromFilename(entry.name) === normalized,
  );

  if (!match) {
    throw new Error("Manual not found");
  }

  return path.join(dir, match.name);
}

async function localeDirExists(locale: UserManualLocale): Promise<boolean> {
  try {
    await access(manualsDirForLocale(locale));
    return true;
  } catch {
    return false;
  }
}

async function listUserManualsForLocale(
  locale: UserManualLocale,
): Promise<UserManualEntry[]> {
  const dir = manualsDirForLocale(locale);
  const entries = await readdir(dir, { withFileTypes: true });
  const manuals: UserManualEntry[] = [];

  for (const entry of entries) {
    if (!entry.isFile() || !entry.name.toLowerCase().endsWith(".md")) {
      continue;
    }
    const filePath = path.join(dir, entry.name);
    const content = await readFile(filePath, "utf8");
    const slug = slugFromFilename(entry.name);
    manuals.push({
      slug,
      title: titleFromMarkdown(content, slug),
      filename: entry.name,
    });
  }

  return manuals.sort((a, b) => {
    if (a.slug === "readme") return -1;
    if (b.slug === "readme") return 1;
    return a.title.localeCompare(b.title, undefined, { sensitivity: "base" });
  });
}

export async function listUserManuals(locale: string): Promise<UserManualEntry[]> {
  const manualLocale = normalizeUserManualLocale(locale);

  if (await localeDirExists(manualLocale)) {
    try {
      return await listUserManualsForLocale(manualLocale);
    } catch {
      // Fall through to English if the locale directory cannot be read.
    }
  }

  if (await localeDirExists("en")) {
    try {
      return await listUserManualsForLocale("en");
    } catch {
      return [];
    }
  }

  return [];
}

async function readUserManualForLocale(
  slug: string,
  locale: UserManualLocale,
): Promise<{ content: string; title: string; slug: string }> {
  const filePath = await findUserManualFilePath(slug, locale);
  const content = await readFile(filePath, "utf8");
  return {
    content,
    title: titleFromMarkdown(content, slug),
    slug: slug.toLowerCase(),
  };
}

export async function readUserManual(
  slug: string,
  locale: string,
): Promise<{ content: string; title: string; slug: string }> {
  const manualLocale = normalizeUserManualLocale(locale);

  try {
    return await readUserManualForLocale(slug, manualLocale);
  } catch {
    if (manualLocale !== "en") {
      return readUserManualForLocale(slug, "en");
    }
    throw new Error("Manual not found");
  }
}
