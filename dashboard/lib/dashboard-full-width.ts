/** Dashboard routes that stay in the narrow centered column (readable prose). */
const NARROW_PATHS = new Set(["/", "/my-data"]);

/**
 * Most operational pages (tables, maps, catalog) use the full content width
 * beside the sidebar.
 */
export function isFullWidthDashboardPath(pathname: string): boolean {
  if (NARROW_PATHS.has(pathname)) {
    return false;
  }
  if (pathname.startsWith("/help")) {
    return false;
  }
  return true;
}