"use client";

import { useCallback, useMemo, useState } from "react";
import Link from "next/link";
import {
  BookOpen,
  Copy,
  ExternalLink,
  FileJson,
  Globe,
  Layers,
  LoaderCircle,
  RefreshCw,
  Search,
  Shield,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { PageHeader } from "@/components/page-header";
import type {
  CatalogDatasetItem,
  CatalogDatasetListResponse,
  CatalogDistributionItem,
} from "@/lib/catalog-types";
import {
  accessLevelKey,
  distributionUsageKey,
} from "@/lib/catalog-usage";
import { FilterSelect } from "@/components/ui/filter-select";
import { cn } from "@/lib/utils";
import { LINK_HIGHLIGHT, SELECTED_LIST_ITEM } from "@/lib/theme-highlights";

type CatalogPanelProps = {
  initialDatasets: CatalogDatasetItem[];
};

function AccessBadge({
  level,
  t,
}: {
  level: string;
  t: (key: string) => string;
}) {
  const key = accessLevelKey(level);
  const tone =
    level === "open"
      ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-900 dark:text-emerald-200"
      : level === "restricted"
        ? "border-amber-500/40 bg-amber-500/10 text-amber-950 dark:text-amber-100"
        : "border-border bg-muted text-muted-foreground";
  return (
    <span
      className={cn(
        "inline-flex border px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide",
        tone,
      )}
    >
      {t(key)}
    </span>
  );
}

function DatasetListItem({
  dataset,
  selected,
  onSelect,
  t,
}: {
  dataset: CatalogDatasetItem;
  selected: boolean;
  onSelect: () => void;
  t: (key: string, values?: Record<string, string | number | Date>) => string;
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={cn(
        "w-full rounded-lg border px-3 py-2 text-left transition-colors",
        selected ? SELECTED_LIST_ITEM : "border-border/70 hover:bg-muted/50",
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="font-medium leading-snug">{dataset.title}</p>
        <AccessBadge level={dataset.access_level} t={t} />
      </div>
      <p className="mt-1 text-sm text-muted-foreground">
        {dataset.upstream_source}
      </p>
      <div className="mt-1.5 flex flex-wrap gap-1">
        {dataset.formats.slice(0, 4).map((format) => (
          <span
            key={format}
            className="rounded bg-muted px-1 py-0.5 font-mono text-[10px] text-muted-foreground"
          >
            {format}
          </span>
        ))}
        {dataset.distributions.length > 0 ? (
          <span className="text-[10px] text-muted-foreground">
            · {dataset.distributions.length}{" "}
            {t("distributions").toLowerCase()}
          </span>
        ) : null}
      </div>
      {dataset.update_frequency_label ? (
        <p className="mt-1 text-xs text-muted-foreground">
          {t("updates", { frequency: dataset.update_frequency_label })}
        </p>
      ) : null}
    </button>
  );
}

function MetadataRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid grid-cols-[9rem_minmax(0,1fr)] gap-2 text-sm">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="break-words">{value}</dd>
    </div>
  );
}

function DistributionCard({
  distribution,
  dataset,
  t,
}: {
  distribution: CatalogDistributionItem;
  dataset: CatalogDatasetItem;
  t: (key: string) => string;
}) {
  const usageKey = distributionUsageKey(distribution.kind);
  const needsAuth =
    distribution.kind === "protected_api" || dataset.access_level !== "open";

  return (
    <li className="rounded-lg border border-border/70 bg-card">
      <div className="flex flex-col gap-2 border-b border-border/50 px-3 py-2 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <p className="text-sm font-medium">{distribution.title}</p>
          <p className="font-mono text-[11px] text-muted-foreground">
            {distribution.format} · {distribution.kind}
            {distribution.media_type ? ` · ${distribution.media_type}` : ""}
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-1.5">
          <a
            href={distribution.url}
            target="_blank"
            rel="noreferrer"
            className={cn(
              buttonVariants({ variant: "outline", size: "sm" }),
              "h-8 gap-1 text-xs",
              LINK_HIGHLIGHT,
            )}
          >
            {t("open")}
            <ExternalLink className="size-3.5" />
          </a>
        </div>
      </div>
      <div className="space-y-1.5 px-3 py-2">
        <p className="text-xs leading-relaxed text-muted-foreground">
          {t(usageKey)}
        </p>
        {needsAuth ? (
          <p className="flex items-center gap-1 text-[11px] text-amber-800 dark:text-amber-200">
            <Shield className="size-3 shrink-0" />
            {t("usage_auth_hint")}
          </p>
        ) : null}
        <p className="break-all font-mono text-[10px] text-muted-foreground">
          {distribution.url}
        </p>
      </div>
    </li>
  );
}

const PUBLIC_LINKS = [
  { href: "/api/backend/catalog.jsonld", key: "link_dcat", icon: FileJson },
  { href: "/api/backend/api/catalog/datasets", key: "link_api", icon: Globe },
  { href: "/api/backend/api/open/layers", key: "link_map_layers", icon: Layers },
  {
    href: "/api/backend/api/open/ngsi-ld/entities",
    key: "link_open_ngsi",
    icon: BookOpen,
  },
] as const;

export function CatalogPanel({ initialDatasets }: CatalogPanelProps) {
  const t = useTranslations("catalog");
  const tCommon = useTranslations("common");
  const [datasets, setDatasets] = useState(initialDatasets);
  const [selectedId, setSelectedId] = useState<string | null>(
    initialDatasets[0]?.id ?? null,
  );
  const [searchQuery, setSearchQuery] = useState("");
  const [themeFilter, setThemeFilter] = useState("all");
  const [formatFilter, setFormatFilter] = useState("all");
  const [pilotFilter, setPilotFilter] = useState("all");
  const [accessFilter, setAccessFilter] = useState("all");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const themes = useMemo(() => {
    const values = new Set<string>();
    for (const dataset of datasets) {
      for (const theme of dataset.themes) {
        values.add(theme);
      }
    }
    return Array.from(values).sort();
  }, [datasets]);

  const formats = useMemo(() => {
    const values = new Set<string>();
    for (const dataset of datasets) {
      for (const format of dataset.formats) {
        values.add(format);
      }
    }
    return Array.from(values).sort();
  }, [datasets]);

  const pilots = useMemo(() => {
    const values = new Set<string>();
    for (const dataset of datasets) {
      for (const pilot of dataset.pilot_cases) {
        values.add(pilot);
      }
    }
    return Array.from(values).sort();
  }, [datasets]);

  const stats = useMemo(() => {
    const open = datasets.filter((d) => d.access_level === "open").length;
    const distributionCount = datasets.reduce(
      (sum, d) => sum + d.distributions.length,
      0,
    );
    return {
      total: datasets.length,
      open,
      distributionCount,
      formatCount: formats.length,
    };
  }, [datasets, formats.length]);

  const filteredDatasets = useMemo(() => {
    const needle = searchQuery.trim().toLowerCase();
    return datasets.filter((dataset) => {
      if (themeFilter !== "all" && !dataset.themes.includes(themeFilter)) {
        return false;
      }
      if (formatFilter !== "all" && !dataset.formats.includes(formatFilter)) {
        return false;
      }
      if (pilotFilter !== "all" && !dataset.pilot_cases.includes(pilotFilter)) {
        return false;
      }
      if (accessFilter !== "all" && dataset.access_level !== accessFilter) {
        return false;
      }
      if (!needle) {
        return true;
      }
      return (
        dataset.title.toLowerCase().includes(needle) ||
        (dataset.title_el?.toLowerCase().includes(needle) ?? false) ||
        dataset.description.toLowerCase().includes(needle) ||
        dataset.upstream_source.toLowerCase().includes(needle) ||
        dataset.id.toLowerCase().includes(needle)
      );
    });
  }, [accessFilter, datasets, formatFilter, pilotFilter, searchQuery, themeFilter]);

  const selectedDataset =
    filteredDatasets.find((dataset) => dataset.id === selectedId) ??
    datasets.find((dataset) => dataset.id === selectedId) ??
    null;

  const refreshDatasets = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch("/api/backend/api/catalog/datasets", {
        cache: "no-store",
      });
      if (!response.ok) {
        throw new Error(`Failed to load catalog (${response.status})`);
      }
      const payload = (await response.json()) as CatalogDatasetListResponse;
      setDatasets(payload.items);
      setSelectedId((current) => {
        if (payload.items.length === 0) {
          return null;
        }
        if (
          current != null &&
          payload.items.some((item) => item.id === current)
        ) {
          return current;
        }
        return payload.items[0].id;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load catalog");
    } finally {
      setLoading(false);
    }
  }, []);

  const copyDatasetId = useCallback(async () => {
    if (!selectedDataset) {
      return;
    }
    try {
      await navigator.clipboard.writeText(selectedDataset.id);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore
    }
  }, [selectedDataset]);

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        icon={BookOpen}
        title={t("page_title")}
        description={t("page_desc")}
        actions={
          <Button
            type="button"
            variant="outline"
            onClick={() => void refreshDatasets()}
            disabled={loading}
          >
            {loading ? (
              <LoaderCircle className="size-4 animate-spin" />
            ) : (
              <RefreshCw className="size-4" />
            )}
            {tCommon("refresh")}
          </Button>
        }
      />

      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: t("stats_total"), value: stats.total },
          { label: t("stats_open"), value: stats.open },
          { label: t("stats_distributions"), value: stats.distributionCount },
          { label: t("stats_formats"), value: stats.formatCount },
        ].map((item) => (
          <div
            key={item.label}
            className="border border-border bg-card px-3 py-2 shadow-sm"
          >
            <p className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
              {item.label}
            </p>
            <p className="text-xl font-semibold tabular-nums">{item.value}</p>
          </div>
        ))}
      </div>

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{t("unavailable")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <div className="grid min-h-[calc(100dvh-14rem)] gap-3 lg:grid-cols-[minmax(260px,300px)_minmax(0,1fr)_minmax(240px,280px)]">
        <section className="flex min-h-0 flex-col border border-border bg-card shadow-sm">
          <div className="border-b border-border/70 px-3 py-2">
            <h2 className="text-sm font-medium">{t("datasets")}</h2>
            <p className="text-xs text-muted-foreground">
              {t("datasets_count", {
                count: filteredDatasets.length,
                total: datasets.length,
              })}
            </p>
          </div>
          <div className="space-y-2 border-b border-border/70 p-3">
            <div className="relative">
              <Search className="absolute left-2.5 top-2.5 size-4 text-muted-foreground" />
              <input
                type="search"
                placeholder={t("search_placeholder")}
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
                className="w-full rounded-md border border-input bg-background py-2 pl-9 pr-3 text-sm"
              />
            </div>
            <div className="flex flex-wrap gap-1.5">
              <FilterSelect
                label={t("filter_theme")}
                value={themeFilter}
                onChange={(event) => setThemeFilter(event.target.value)}
                className="max-w-full rounded-md border border-input bg-background px-2 py-1 text-xs"
              >
                <option value="all">{t("all_themes")}</option>
                {themes.map((theme) => (
                  <option key={theme} value={theme}>
                    {theme}
                  </option>
                ))}
              </FilterSelect>
              <FilterSelect
                label={t("filter_format")}
                value={formatFilter}
                onChange={(event) => setFormatFilter(event.target.value)}
                className="max-w-full rounded-md border border-input bg-background px-2 py-1 text-xs"
              >
                <option value="all">{t("all_formats")}</option>
                {formats.map((format) => (
                  <option key={format} value={format}>
                    {format}
                  </option>
                ))}
              </FilterSelect>
              <FilterSelect
                label={t("filter_pilot")}
                value={pilotFilter}
                onChange={(event) => setPilotFilter(event.target.value)}
                className="max-w-full rounded-md border border-input bg-background px-2 py-1 text-xs"
              >
                <option value="all">{t("all_pilots")}</option>
                {pilots.map((pilot) => (
                  <option key={pilot} value={pilot}>
                    {pilot}
                  </option>
                ))}
              </FilterSelect>
              <FilterSelect
                label={t("filter_access")}
                value={accessFilter}
                onChange={(event) => setAccessFilter(event.target.value)}
                className="max-w-full rounded-md border border-input bg-background px-2 py-1 text-xs"
              >
                <option value="all">{t("all_access")}</option>
                <option value="open">{t("access_open")}</option>
                <option value="restricted">{t("access_restricted")}</option>
              </FilterSelect>
            </div>
          </div>
          <div className="min-h-0 flex-1 space-y-2 overflow-y-auto p-2">
            {filteredDatasets.length === 0 ? (
              <p className="px-1 text-sm text-muted-foreground">
                {t("no_match")}
              </p>
            ) : (
              filteredDatasets.map((dataset) => (
                <DatasetListItem
                  key={dataset.id}
                  dataset={dataset}
                  selected={selectedId === dataset.id}
                  onSelect={() => setSelectedId(dataset.id)}
                  t={t}
                />
              ))
            )}
          </div>
        </section>

        <section className="flex min-h-0 min-w-0 flex-col border border-border bg-card shadow-sm">
          {selectedDataset ? (
            <>
              <div className="space-y-1 border-b border-primary/20 bg-primary/5 px-3 py-2.5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <h2 className="text-base font-semibold">{selectedDataset.title}</h2>
                  <AccessBadge level={selectedDataset.access_level} t={t} />
                </div>
                {selectedDataset.title_el ? (
                  <p className="text-sm text-muted-foreground">
                    {selectedDataset.title_el}
                  </p>
                ) : null}
                <div className="flex flex-wrap items-center gap-2">
                  <code className="font-mono text-[11px] text-muted-foreground">
                    {selectedDataset.id}
                  </code>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-7 gap-1 px-2 text-xs"
                    onClick={() => void copyDatasetId()}
                  >
                    <Copy className="size-3" />
                    {copied ? t("copied") : t("copy_id")}
                  </Button>
                  {selectedDataset.upstream_url ? (
                    <a
                      href={selectedDataset.upstream_url}
                      target="_blank"
                      rel="noreferrer"
                      className={cn("text-xs", LINK_HIGHLIGHT)}
                    >
                      {t("upstream_portal")}
                    </a>
                  ) : null}
                </div>
              </div>
              <div className="min-h-0 flex-1 space-y-5 overflow-y-auto p-3">
                <p className="text-sm leading-relaxed text-muted-foreground">
                  {selectedDataset.description}
                </p>

                <div>
                  <h3 className="mb-2 text-sm font-medium">{t("how_to_use")}</h3>
                  <p className="mb-3 text-xs text-muted-foreground">
                    {t("how_to_use_desc")}
                  </p>
                  <ul className="space-y-3">
                    {selectedDataset.distributions.map((distribution) => (
                      <DistributionCard
                        key={distribution.id}
                        distribution={distribution}
                        dataset={selectedDataset}
                        t={t}
                      />
                    ))}
                  </ul>
                  {selectedDataset.distributions.length === 0 ? (
                    <p className="text-sm text-muted-foreground">
                      {t("no_distributions")}
                    </p>
                  ) : null}
                </div>

                <dl className="space-y-2 border-t border-border/70 pt-4">
                  <MetadataRow
                    label={t("upstream")}
                    value={selectedDataset.upstream_source}
                  />
                  <MetadataRow
                    label={t("license")}
                    value={selectedDataset.license_id}
                  />
                  <MetadataRow
                    label={t("update")}
                    value={
                      selectedDataset.update_frequency_label ??
                      selectedDataset.cron_schedule ??
                      "—"
                    }
                  />
                  <MetadataRow
                    label={t("pipeline")}
                    value={selectedDataset.pipeline_graph ?? "—"}
                  />
                  <MetadataRow
                    label={t("ngsi_type")}
                    value={selectedDataset.ngsi_entity_type ?? "—"}
                  />
                  <MetadataRow
                    label={t("themes")}
                    value={selectedDataset.themes.join(", ") || "—"}
                  />
                  <MetadataRow
                    label={t("pilot_cases")}
                    value={selectedDataset.pilot_cases.join(", ") || "—"}
                  />
                  <MetadataRow
                    label={t("spatial")}
                    value={selectedDataset.spatial_coverage}
                  />
                </dl>
              </div>
            </>
          ) : (
            <div className="flex flex-1 items-center justify-center p-8 text-center text-sm text-muted-foreground">
              {t("select_dataset")}
            </div>
          )}
        </section>

        <aside className="hidden min-h-0 flex-col gap-3 lg:flex">
          <section className="border border-border bg-card p-3 shadow-sm">
            <h3 className="text-sm font-medium">{t("public_endpoints")}</h3>
            <p className="mt-1 text-xs text-muted-foreground">
              {t("public_endpoints_desc")}
            </p>
            <ul className="mt-3 space-y-2">
              {PUBLIC_LINKS.map((link) => {
                const Icon = link.icon;
                return (
                  <li key={link.key}>
                    <a
                      href={link.href}
                      target="_blank"
                      rel="noreferrer"
                      className={cn(
                        "flex items-center gap-2 rounded-md border border-border/60 px-2 py-1.5 text-xs hover:bg-muted/50",
                        LINK_HIGHLIGHT,
                      )}
                    >
                      <Icon className="size-3.5 shrink-0 opacity-70" />
                      <span>{t(link.key)}</span>
                      <ExternalLink className="ml-auto size-3 opacity-60" />
                    </a>
                  </li>
                );
              })}
            </ul>
            <Link
              href="/map"
              className={cn(
                buttonVariants({ variant: "outline", size: "sm" }),
                "mt-3 w-full text-xs",
              )}
            >
              {t("open_flood_map")}
            </Link>
          </section>
          <section className="border border-dashed border-border bg-muted/15 p-3">
            <h3 className="text-sm font-medium">{t("availability_title")}</h3>
            <ul className="mt-2 space-y-2 text-xs leading-relaxed text-muted-foreground">
              <li>{t("availability_open")}</li>
              <li>{t("availability_restricted")}</li>
              <li>{t("availability_catalog_note")}</li>
            </ul>
          </section>
        </aside>
      </div>
    </div>
  );
}