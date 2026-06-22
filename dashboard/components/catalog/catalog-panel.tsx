"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { BookOpen, ExternalLink, LoaderCircle, RefreshCw, Search } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type {
  CatalogDatasetItem,
  CatalogDatasetListResponse,
} from "@/lib/catalog-types";
import { cn } from "@/lib/utils";

type CatalogPanelProps = {
  initialDatasets: CatalogDatasetItem[];
};

const API_BASE =
  process.env.NEXT_PUBLIC_BACKEND_URL?.replace(/\/$/, "") ??
  "http://localhost:8000";

function DatasetListItem({
  dataset,
  selected,
  onSelect,
}: {
  dataset: CatalogDatasetItem;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={cn(
        "w-full rounded-lg border px-3 py-2 text-left transition-colors",
        selected
          ? "border-primary bg-primary/5"
          : "border-border/70 hover:bg-muted/50",
      )}
    >
      <p className="font-medium leading-snug">{dataset.title}</p>
      <p className="mt-1 text-sm text-muted-foreground">
        {dataset.upstream_source}
      </p>
      {dataset.update_frequency_label ? (
        <p className="mt-1 text-xs text-muted-foreground">
          Updates {dataset.update_frequency_label}
        </p>
      ) : null}
    </button>
  );
}

function MetadataRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid grid-cols-[9rem_1fr] gap-2 text-sm">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="break-words">{value}</dd>
    </div>
  );
}

export function CatalogPanel({ initialDatasets }: CatalogPanelProps) {
  const [datasets, setDatasets] = useState(initialDatasets);
  const [selectedId, setSelectedId] = useState<string | null>(
    initialDatasets[0]?.id ?? null,
  );
  const [searchQuery, setSearchQuery] = useState("");
  const [themeFilter, setThemeFilter] = useState("all");
  const [formatFilter, setFormatFilter] = useState("all");
  const [pilotFilter, setPilotFilter] = useState("all");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
      if (!needle) {
        return true;
      }
      return (
        dataset.title.toLowerCase().includes(needle) ||
        (dataset.title_el?.toLowerCase().includes(needle) ?? false) ||
        dataset.description.toLowerCase().includes(needle) ||
        dataset.upstream_source.toLowerCase().includes(needle)
      );
    });
  }, [datasets, formatFilter, pilotFilter, searchQuery, themeFilter]);

  const selectedDataset =
    filteredDatasets.find((dataset) => dataset.id === selectedId) ??
    datasets.find((dataset) => dataset.id === selectedId) ??
    null;

  const refreshDatasets = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (searchQuery.trim()) {
        params.set("q", searchQuery.trim());
      }
      if (themeFilter !== "all") {
        params.set("theme", themeFilter);
      }
      if (formatFilter !== "all") {
        params.set("format", formatFilter);
      }
      if (pilotFilter !== "all") {
        params.set("pilot_case", pilotFilter);
      }
      const query = params.toString();
      const response = await fetch(
        `/api/backend/api/catalog/datasets${query ? `?${query}` : ""}`,
        { cache: "no-store" },
      );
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
  }, [formatFilter, pilotFilter, searchQuery, themeFilter]);

  useEffect(() => {
    void refreshDatasets();
  }, [refreshDatasets]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <BookOpen className="size-6 text-primary" />
            <h1 className="text-2xl font-semibold tracking-tight">
              Open data catalog
            </h1>
          </div>
          <p className="max-w-2xl text-sm text-muted-foreground">
            Searchable metadata for GeoTwin ingestion pipelines. Distributions
            link to Garage storage, REST APIs, and Scorpio NGSI-LD endpoints.
            DCAT-AP 3.0 export:{" "}
            <a
              href={`${API_BASE}/catalog.jsonld`}
              className="font-medium text-primary underline-offset-4 hover:underline"
              target="_blank"
              rel="noreferrer"
            >
              catalog.jsonld
            </a>
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => void refreshDatasets()}
          disabled={loading}
        >
          {loading ? (
            <LoaderCircle className="size-4 animate-spin" />
          ) : (
            <RefreshCw className="size-4" />
          )}
          Refresh
        </Button>
      </div>

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>Catalog unavailable</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[minmax(0,320px)_1fr]">
        <Card className="border-border/70">
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Datasets</CardTitle>
            <CardDescription>
              {filteredDatasets.length} of {datasets.length} datasets
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="relative">
              <Search className="absolute left-2.5 top-2.5 size-4 text-muted-foreground" />
              <input
                type="search"
                placeholder="Search title, description, source…"
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
                className="w-full rounded-md border border-input bg-background py-2 pl-9 pr-3 text-sm"
              />
            </div>

            <div className="flex flex-wrap gap-1.5">
              <select
                value={themeFilter}
                onChange={(event) => setThemeFilter(event.target.value)}
                className="rounded-md border border-input bg-background px-2 py-1 text-xs"
              >
                <option value="all">All themes</option>
                {themes.map((theme) => (
                  <option key={theme} value={theme}>
                    {theme}
                  </option>
                ))}
              </select>
              <select
                value={formatFilter}
                onChange={(event) => setFormatFilter(event.target.value)}
                className="rounded-md border border-input bg-background px-2 py-1 text-xs"
              >
                <option value="all">All formats</option>
                {formats.map((format) => (
                  <option key={format} value={format}>
                    {format}
                  </option>
                ))}
              </select>
              <select
                value={pilotFilter}
                onChange={(event) => setPilotFilter(event.target.value)}
                className="rounded-md border border-input bg-background px-2 py-1 text-xs"
              >
                <option value="all">All pilots</option>
                {pilots.map((pilot) => (
                  <option key={pilot} value={pilot}>
                    {pilot}
                  </option>
                ))}
              </select>
            </div>

            <div className="max-h-[520px] space-y-2 overflow-y-auto pr-1">
              {filteredDatasets.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No datasets match the current filters.
                </p>
              ) : (
                filteredDatasets.map((dataset) => (
                  <DatasetListItem
                    key={dataset.id}
                    dataset={dataset}
                    selected={selectedId === dataset.id}
                    onSelect={() => setSelectedId(dataset.id)}
                  />
                ))
              )}
            </div>
          </CardContent>
        </Card>

        <Card className="border-border/70">
          {selectedDataset ? (
            <>
              <CardHeader>
                <CardTitle>{selectedDataset.title}</CardTitle>
                {selectedDataset.title_el ? (
                  <CardDescription>{selectedDataset.title_el}</CardDescription>
                ) : null}
              </CardHeader>
              <CardContent className="space-y-6">
                <p className="text-sm leading-relaxed text-muted-foreground">
                  {selectedDataset.description}
                </p>

                <div className="space-y-2">
                  <h2 className="text-sm font-medium">Distributions</h2>
                  <ul className="space-y-2">
                    {selectedDataset.distributions.map((distribution) => (
                      <li
                        key={distribution.id}
                        className="flex items-start justify-between gap-3 rounded-lg border border-border/70 px-3 py-2"
                      >
                        <div>
                          <p className="text-sm font-medium">
                            {distribution.title}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {distribution.format} · {distribution.kind}
                          </p>
                        </div>
                        <a
                          href={distribution.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex shrink-0 items-center gap-1 text-sm font-medium text-primary underline-offset-4 hover:underline"
                        >
                          Open
                          <ExternalLink className="size-3.5" />
                        </a>
                      </li>
                    ))}
                  </ul>
                </div>

                <dl className="space-y-2">
                  <MetadataRow
                    label="Upstream"
                    value={selectedDataset.upstream_source}
                  />
                  <MetadataRow
                    label="License"
                    value={selectedDataset.license_id}
                  />
                  <MetadataRow
                    label="Update"
                    value={
                      selectedDataset.update_frequency_label ??
                      selectedDataset.cron_schedule ??
                      "—"
                    }
                  />
                  <MetadataRow
                    label="Pipeline"
                    value={selectedDataset.pipeline_graph ?? "—"}
                  />
                  <MetadataRow
                    label="NGSI type"
                    value={selectedDataset.ngsi_entity_type ?? "—"}
                  />
                  <MetadataRow
                    label="Themes"
                    value={selectedDataset.themes.join(", ") || "—"}
                  />
                  <MetadataRow
                    label="Pilot cases"
                    value={selectedDataset.pilot_cases.join(", ") || "—"}
                  />
                  <MetadataRow
                    label="Spatial"
                    value={selectedDataset.spatial_coverage}
                  />
                </dl>
              </CardContent>
            </>
          ) : (
            <CardContent className="py-12 text-center text-sm text-muted-foreground">
              Select a dataset to view metadata and distribution links.
            </CardContent>
          )}
        </Card>
      </div>
    </div>
  );
}
