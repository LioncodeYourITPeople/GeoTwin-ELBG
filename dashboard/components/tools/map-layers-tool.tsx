"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Layers, LoaderCircle, Map, Play, RefreshCw } from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  enqueuePipelineGraph,
  fetchPipelineGraphs,
} from "@/lib/pipelines-ops";
import {
  MAP_LAYER_PIPELINES,
  type MapLayerPipelineSpec,
} from "@/lib/map-layer-pipelines";

import { JobMonitor } from "./job-monitor";

function describeCron(
  spec: MapLayerPipelineSpec,
  t: (key: string) => string,
): string {
  switch (spec.graph) {
    case "reference_geodata":
      return t("cron_reference_geodata");
    case "scorpio_to_postgis":
      return t("cron_scorpio_sync");
    case "sentinel_openeo":
      return t("cron_sentinel_openeo");
    case "dem_openeo":
      return t("cron_dem_openeo");
    default:
      return spec.scheduleUtc;
  }
}

function layerKindLabel(
  kind: MapLayerPipelineSpec["layerKind"],
  t: (key: string) => string,
): string {
  switch (kind) {
    case "vector_reference":
      return t("kind_vector_reference");
    case "vector_entities":
      return t("kind_vector_entities");
    case "raster":
      return t("kind_raster");
    default:
      return kind;
  }
}

export function MapLayersTool() {
  const t = useTranslations("tools");
  const tc = useTranslations("common");
  const [descriptions, setDescriptions] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [monitorJobId, setMonitorJobId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const graphs = await fetchPipelineGraphs();
      const next: Record<string, string> = {};
      for (const graph of graphs) {
        if (graph.description) {
          next[graph.name] = graph.description;
        }
      }
      setDescriptions(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("map_layers_load_error"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  const rows = useMemo(
    () =>
      MAP_LAYER_PIPELINES.map((spec) => ({
        ...spec,
        description: descriptions[spec.graph] ?? null,
      })),
    [descriptions],
  );

  const runGraph = useCallback(
    async (graphName: string) => {
      setRunning(graphName);
      setError(null);
      setSuccess(null);
      try {
        const result = await enqueuePipelineGraph(graphName);
        setMonitorJobId(result.job_id);
        setSuccess(t("backfill_queued", { jobId: result.job_id }));
      } catch (err) {
        setError(err instanceof Error ? err.message : t("map_layers_run_error"));
      } finally {
        setRunning(null);
      }
    },
    [t],
  );

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg">
          <Layers className="size-5 text-primary" aria-hidden />
          {t("map_layers_title")}
        </CardTitle>
        <CardDescription>{t("map_layers_description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-sm text-muted-foreground">{t("map_layers_cron_note")}</p>
        <div className="rounded-md border border-border/70 bg-muted/20 px-3 py-2 text-sm text-muted-foreground">
          <p className="font-medium text-foreground">{t("map_layers_recommended_order")}</p>
          <ol className="mt-1 list-decimal space-y-0.5 pl-5">
            <li>{t("map_layers_order_reference")}</li>
            <li>{t("map_layers_order_scorpio")}</li>
            <li>{t("map_layers_order_raster")}</li>
          </ol>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="outline" onClick={() => void load()} disabled={loading}>
            {loading ? (
              <LoaderCircle className="size-4 animate-spin" aria-hidden />
            ) : (
              <RefreshCw className="size-4" aria-hidden />
            )}
            {tc("refresh")}
          </Button>
          <Link href="/map" className={buttonVariants({ variant: "outline", size: "default" })}>
            <Map className="size-4" aria-hidden />
            {t("map_layers_open_map")}
          </Link>
        </div>

        {error ? (
          <Alert variant="destructive">
            <AlertTitle>{tc("error")}</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        {success ? (
          <Alert>
            <AlertTitle>{tc("success")}</AlertTitle>
            <AlertDescription className="flex flex-wrap items-center gap-2">
              {success}
              <Link href="/jobs" className={buttonVariants({ variant: "link", size: "sm" })}>
                {t("open_job_queue")}
              </Link>
            </AlertDescription>
          </Alert>
        ) : null}
        {monitorJobId ? <JobMonitor jobId={monitorJobId} /> : null}

        {loading ? (
          <p className="text-sm text-muted-foreground">{tc("loading")}</p>
        ) : (
          <div className="overflow-x-auto rounded-md border">
            <table className="w-full min-w-[40rem] text-sm">
              <thead className="bg-muted/50 text-left text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 font-medium">{t("pipeline_name")}</th>
                  <th className="px-3 py-2 font-medium">{t("map_layers_col_kind")}</th>
                  <th className="px-3 py-2 font-medium">{t("map_layers_col_schedule")}</th>
                  <th className="px-3 py-2 font-medium">{t("pipeline_description")}</th>
                  <th className="px-3 py-2 font-medium">{t("actions")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.graph} className="border-t">
                    <td className="px-3 py-2">
                      <div className="font-mono text-xs">{row.graph}</div>
                      <div className="text-[11px] text-muted-foreground">
                        make {row.makefileTarget}
                      </div>
                    </td>
                    <td className="px-3 py-2 text-muted-foreground">
                      {layerKindLabel(row.layerKind, t)}
                    </td>
                    <td className="px-3 py-2 text-xs text-muted-foreground">
                      {describeCron(row, t)}
                    </td>
                    <td className="px-3 py-2 text-muted-foreground">
                      {row.description ?? "—"}
                    </td>
                    <td className="px-3 py-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        disabled={running === row.graph}
                        onClick={() => void runGraph(row.graph)}
                      >
                        {running === row.graph ? (
                          <LoaderCircle className="size-3 animate-spin" aria-hidden />
                        ) : (
                          <Play className="size-3" aria-hidden />
                        )}
                        {t("pipeline_run")}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}