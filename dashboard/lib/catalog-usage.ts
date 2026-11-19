/** DCAT distribution `kind` values from catalog/datasets.yaml */
export const CATALOG_DISTRIBUTION_KINDS = [
  "api",
  "garage_prefix",
  "scorpio_entities",
  "protected_api",
] as const;

export type CatalogDistributionKind = (typeof CATALOG_DISTRIBUTION_KINDS)[number];

export function distributionUsageKey(kind: string): string {
  const normalized = kind.trim().toLowerCase();
  if (
    (CATALOG_DISTRIBUTION_KINDS as readonly string[]).includes(normalized)
  ) {
    return `usage_kind_${normalized}`;
  }
  return "usage_kind_default";
}

export function accessLevelKey(level: string): string {
  const normalized = level.trim().toLowerCase();
  if (normalized === "open") {
    return "access_open";
  }
  if (normalized === "restricted") {
    return "access_restricted";
  }
  if (normalized === "confidential") {
    return "access_confidential";
  }
  return "access_unknown";
}