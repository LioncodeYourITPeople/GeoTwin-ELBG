/**
 * User-facing data paths (e.g. `.geotwin/ml/runs/.../artifacts`).
 * Absolute repo paths are shortened; short ids and API paths are left unchanged.
 */
export function formatDataPath(path: string): string {
  const normalized = path.replace(/\\/g, "/");
  const marker = ".geotwin/";
  const idx = normalized.indexOf(marker);
  if (idx >= 0) {
    return normalized.slice(idx);
  }
  const looksAbsolute =
    normalized.startsWith("/") || /^[A-Za-z]:\//.test(normalized);
  if (!looksAbsolute) {
    return normalized;
  }
  const slash = normalized.lastIndexOf("/");
  return slash >= 0 ? normalized.slice(slash + 1) : normalized;
}

function shortenPathLikeString(text: string): string {
  const normalized = text.replace(/\\/g, "/");
  const marker = ".geotwin/";
  const idx = normalized.indexOf(marker);
  if (idx >= 0) {
    return normalized.slice(idx);
  }
  const looksAbsolute =
    normalized.startsWith("/") || /^[A-Za-z]:\//.test(normalized);
  if (looksAbsolute) {
    return formatDataPath(normalized);
  }
  return text;
}

/** Best-effort mirror of API ``relativize_paths`` for JSON shown in the UI. */
export function relativizeDataPaths<T>(value: T): T {
  if (value === null || value === undefined) {
    return value;
  }
  if (Array.isArray(value)) {
    return value.map((item) => relativizeDataPaths(item)) as T;
  }
  if (typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [key, nested] of Object.entries(value as Record<string, unknown>)) {
      out[key] = relativizeDataPaths(nested);
    }
    return out as T;
  }
  if (typeof value === "string") {
    if (value.includes("\n")) {
      return value
        .split("\n")
        .map((line) =>
          line.includes(".geotwin/") || line.startsWith("/") || /^[A-Za-z]:\\/.test(line)
            ? shortenPathLikeString(line)
            : line,
        )
        .join("\n") as T;
    }
    if (
      value.includes(".geotwin/") ||
      value.startsWith("/") ||
      /^[A-Za-z]:\//.test(value)
    ) {
      return shortenPathLikeString(value) as T;
    }
    return value;
  }
  return value;
}

export function stringifyForDisplay(value: unknown, space = 2): string {
  return JSON.stringify(relativizeDataPaths(value), null, space);
}