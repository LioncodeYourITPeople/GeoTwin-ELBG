"use client";

import { useCallback, useState } from "react";
import {
  CheckCircle2,
  CircleDashed,
  CircleX,
  ClipboardCopy,
  Database,
  LoaderCircle,
  Play,
  RefreshCw,
  Satellite,
} from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { formatFlowTestReportForCopy } from "@/lib/format-flow-test-report";
import type {
  FlowStepResult,
  FlowTestReport,
  HistorizationStatus,
  ObservationHistoryItem,
} from "@/lib/ngsi-types";
import { cn } from "@/lib/utils";

const stepMeta: Record<
  FlowStepResult["status"],
  { icon: typeof CheckCircle2; className: string }
> = {
  ok: { icon: CheckCircle2, className: "text-emerald-600 dark:text-emerald-400" },
  failed: { icon: CircleX, className: "text-destructive" },
  skipped: { icon: CircleDashed, className: "text-muted-foreground" },
};

const overallLabel: Record<FlowTestReport["overall"], string> = {
  passed: "End-to-end flow passed",
  failed: "Flow test failed",
  skipped: "Flow test skipped",
};

function StepRow({ step }: { step: FlowStepResult }) {
  const meta = stepMeta[step.status];
  const Icon = meta.icon;

  return (
    <div className="flex gap-3 border-b border-border/70 py-3 last:border-b-0">
      <Icon className={cn("mt-0.5 size-4 shrink-0", meta.className)} />
      <div className="min-w-0 flex-1 space-y-1">
        <p className="font-medium">{step.step.replaceAll("_", " ")}</p>
        <p className="text-sm text-muted-foreground">{step.detail}</p>
      </div>
      {step.duration_ms > 0 ? (
        <span className="text-xs text-muted-foreground">{step.duration_ms} ms</span>
      ) : null}
    </div>
  );
}

function HistoryRow({ item }: { item: ObservationHistoryItem }) {
  return (
    <div className="border-b border-border/70 py-3 last:border-b-0">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-xs">{item.entity_type}</span>
        <span className="text-xs text-muted-foreground">{item.source}</span>
      </div>
      <p className="truncate font-mono text-xs text-muted-foreground">
        {item.entity_id}
      </p>
      <p className="text-sm text-muted-foreground">
        observed {new Date(item.observed_at).toLocaleString()}
      </p>
    </div>
  );
}

type FlowTestPanelProps = {
  initialHistorization: HistorizationStatus | null;
  initialHistory: ObservationHistoryItem[];
};

export function FlowTestPanel({
  initialHistorization,
  initialHistory,
}: FlowTestPanelProps) {
  const [report, setReport] = useState<FlowTestReport | null>(null);
  const [historization, setHistorization] = useState<HistorizationStatus | null>(
    initialHistorization,
  );
  const [history, setHistory] = useState<ObservationHistoryItem[]>(initialHistory);
  const [isRunning, setIsRunning] = useState(false);
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle");
  const [error, setError] = useState<string | null>(null);

  const loadStatus = useCallback(async () => {
    try {
      const historyResponse = await fetch(
        "/api/ngsi-ld/status?limit=8&entity_type=AirQualityObserved",
        { cache: "no-store" },
      );
      if (!historyResponse.ok) {
        throw new Error("Could not load observation history");
      }
      const historyPayload =
        (await historyResponse.json()) as { items: ObservationHistoryItem[] };
      setHistory(historyPayload.items);

      const statusResponse = await fetch(
        "/api/ngsi-ld/status?view=historization",
        { cache: "no-store" },
      );
      if (statusResponse.ok) {
        setHistorization((await statusResponse.json()) as HistorizationStatus);
      }
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Could not load NGSI-LD status",
      );
    }
  }, []);

  const runFlowTest = useCallback(async () => {
    setIsRunning(true);
    setError(null);
    setCopyState("idle");
    try {
      const response = await fetch("/api/ngsi-ld/flow-test", {
        method: "POST",
        cache: "no-store",
      });
      if (!response.ok) {
        let message = `Flow test failed (${response.status})`;
        try {
          const payload = (await response.json()) as {
            error?: string;
            detail?: string;
          };
          message = payload.error ?? payload.detail ?? message;
        } catch {
          // ignore JSON parse errors
        }
        throw new Error(message);
      }
      const payload = (await response.json()) as FlowTestReport;
      setReport(payload);
      await loadStatus();
    } catch (runError) {
      setError(
        runError instanceof Error ? runError.message : "Flow test failed",
      );
    } finally {
      setIsRunning(false);
    }
  }, [loadStatus]);

  const copyResults = useCallback(async () => {
    if (!report) {
      return;
    }

    try {
      await navigator.clipboard.writeText(formatFlowTestReportForCopy(report));
      setCopyState("copied");
      window.setTimeout(() => setCopyState("idle"), 2000);
    } catch {
      setCopyState("failed");
      window.setTimeout(() => setCopyState("idle"), 2000);
    }
  }, [report]);

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <Satellite className="size-5 text-primary" />
            <h1 className="page-title-accent text-3xl font-semibold tracking-tight">
              NGSI-LD flow test
            </h1>
          </div>
          <p className="max-w-2xl text-muted-foreground">
            Seeds FIWARE Smart Data Model entities in Scorpio, registers
            subscriptions to the REST API, publishes an update, and verifies
            historization in TimescaleDB and Scorpio PostGIS.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => void loadStatus()}
            disabled={isRunning}
          >
            <RefreshCw className="size-4" />
            Refresh
          </Button>
          <Button type="button" onClick={() => void runFlowTest()} disabled={isRunning}>
            {isRunning ? (
              <LoaderCircle className="size-4 animate-spin" />
            ) : (
              <Play className="size-4" />
            )}
            Run flow test
          </Button>
        </div>
      </section>

      {error ? (
        <Alert variant="destructive">
          <CircleX className="size-4" />
          <AlertTitle>Operation failed</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {report ? (
        <Card
          className={cn(
            "border",
            report.overall === "passed" && "border-emerald-500/30 bg-emerald-500/5",
            report.overall === "failed" && "border-destructive/30 bg-destructive/5",
          )}
        >
          <CardHeader className="flex flex-row items-start justify-between gap-4 space-y-0">
            <div className="space-y-1.5">
              <CardTitle>{overallLabel[report.overall]}</CardTitle>
              <CardDescription>
                Seeded {report.entities_seeded} entities, registered{" "}
                {report.subscriptions_registered} subscriptions
              </CardDescription>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="shrink-0"
              onClick={() => void copyResults()}
            >
              <ClipboardCopy className="size-4" />
              {copyState === "copied" ? "Copied" : "Copy results"}
            </Button>
          </CardHeader>
          <CardContent className="pt-0">
            {report.steps.map((step) => (
              <StepRow key={`${step.step}-${step.detail}`} step={step} />
            ))}
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2">
        <Card className="border-border/70">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Database className="size-4" />
              Historization targets
            </CardTitle>
            <CardDescription>
              Where observation payloads are stored over time
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {historization ? (
              <>
                <p>
                  <span className="font-medium">TimescaleDB</span> —{" "}
                  {historization.timescale}
                </p>
                <p>
                  <span className="font-medium">Scorpio PostGIS</span> —{" "}
                  {historization.postgis}
                </p>
              </>
            ) : (
              <p className="text-muted-foreground">Loading status…</p>
            )}
          </CardContent>
        </Card>

        <Card className="border-border/70">
          <CardHeader>
            <CardTitle>Recent AirQualityObserved history</CardTitle>
            <CardDescription>
              Rows persisted from Scorpio notifications or flow tests
            </CardDescription>
          </CardHeader>
          <CardContent className="pt-0">
            {history.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No historized observations yet. Run the flow test to populate.
              </p>
            ) : (
              history.map((item) => <HistoryRow key={item.id} item={item} />)
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
