"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { LoaderCircle, Play, RefreshCw, Workflow } from "lucide-react";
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
  type PipelineGraphInfo,
} from "@/lib/pipelines-ops";
import { cn } from "@/lib/utils";

import { JobMonitor } from "./job-monitor";

export function IngestionPipelinesTool() {
  const t = useTranslations("tools");
  const tc = useTranslations("common");
  const [graphs, setGraphs] = useState<PipelineGraphInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [monitorJobId, setMonitorJobId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setGraphs(await fetchPipelineGraphs());
    } catch (err) {
      setGraphs([]);
      setError(err instanceof Error ? err.message : t("pipelines_load_error"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  const runGraph = useCallback(
    async (name: string) => {
      if (name === "all" && !window.confirm(t("pipelines_run_all_confirm"))) {
        return;
      }
      setRunning(name);
      setError(null);
      setSuccess(null);
      try {
        const result = await enqueuePipelineGraph(name);
        setMonitorJobId(result.job_id);
        setSuccess(t("backfill_queued", { jobId: result.job_id }));
      } catch (err) {
        setError(err instanceof Error ? err.message : t("pipelines_run_error"));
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
          <Workflow className="size-5 text-primary" aria-hidden />
          {t("pipelines_title")}
        </CardTitle>
        <CardDescription>{t("pipelines_description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="outline" onClick={() => void load()} disabled={loading}>
            {loading ? (
              <LoaderCircle className="size-4 animate-spin" aria-hidden />
            ) : (
              <RefreshCw className="size-4" aria-hidden />
            )}
            {tc("refresh")}
          </Button>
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
            <table className="w-full min-w-[36rem] text-sm">
              <thead className="bg-muted/50 text-left text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 font-medium">{t("pipeline_name")}</th>
                  <th className="px-3 py-2 font-medium">{t("pipeline_description")}</th>
                  <th className="px-3 py-2 font-medium">{t("actions")}</th>
                </tr>
              </thead>
              <tbody>
                {graphs.map((graph) => (
                  <tr
                    key={graph.name}
                    className={cn("border-t", graph.name === "all" && "bg-amber-500/5")}
                  >
                    <td className="px-3 py-2 font-mono text-xs">{graph.name}</td>
                    <td className="px-3 py-2 text-muted-foreground">
                      {graph.description ?? "—"}
                    </td>
                    <td className="px-3 py-2">
                      <Button
                        type="button"
                        size="sm"
                        variant={graph.name === "all" ? "destructive" : "secondary"}
                        disabled={running === graph.name}
                        onClick={() => void runGraph(graph.name)}
                      >
                        {running === graph.name ? (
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