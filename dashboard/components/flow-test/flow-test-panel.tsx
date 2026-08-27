"use client";

import { useCallback, useState } from "react";
import { useTranslations } from "next-intl";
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
import { PageHeader } from "@/components/page-header";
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
  const t = useTranslations("flow_test");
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
        {t('observed_at', { time: new Date(item.observed_at).toLocaleString() })}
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
  const t = useTranslations("flow_test");
  const tc = useTranslations("common");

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
        throw new Error(t('load_history_error'));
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
          : t('load_status_error'),
      );
    }
  }, [t]);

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
        let message = t('flow_test_failed', { status: response.status });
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
      const payload = (await response.json()) as unknown;
      const { resolveQueuedResult } = await import("@/lib/job-tracker");
      const resolved = await resolveQueuedResult<FlowTestReport>(payload);
      setReport(resolved.result);
      await loadStatus();
    } catch (runError) {
      setError(
        runError instanceof Error ? runError.message : t('failed'),
      );
    } finally {
      setIsRunning(false);
    }
  }, [loadStatus, t]);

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
      <PageHeader
        icon={Satellite}
        title={t('page_title')}
        description={t('page_desc')}
        actions={
          <>
            <Button
              type="button"
              variant="outline"
              onClick={() => void loadStatus()}
              disabled={isRunning}
            >
              <RefreshCw className="size-4" />
              {tc('refresh')}
            </Button>
            <Button type="button" onClick={() => void runFlowTest()} disabled={isRunning}>
              {isRunning ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <Play className="size-4" />
              )}
              {t('run_test')}
            </Button>
          </>
        }
      />

      {error ? (
        <Alert variant="destructive">
          <CircleX className="size-4" />
          <AlertTitle>{t('operation_failed')}</AlertTitle>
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
              <CardTitle>{t(report.overall)}</CardTitle>
              <CardDescription>{t('seeded_entities', { n: report.entities_seeded })}</CardDescription>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="shrink-0"
              onClick={() => void copyResults()}
            >
              <ClipboardCopy className="size-4" />
              {copyState === "copied" ? tc('copied') : t('copy_results')}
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
              {t('targets_title')}
            </CardTitle>
            <CardDescription>{t('targets_desc')}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {historization ? (
              <>
                <p>{t('timescaledb', { status: historization.timescale })}</p>
                <p>{t('scorpio_postgis', { status: historization.postgis })}</p>
              </>
            ) : (
              <p className="text-muted-foreground">{t('loading_status')}</p>
            )}
          </CardContent>
        </Card>

        <Card className="border-border/70">
          <CardHeader>
            <CardTitle>{t('history_title')}</CardTitle>
            <CardDescription>{t('history_desc')}</CardDescription>
          </CardHeader>
          <CardContent className="pt-0">
            {history.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                {t('no_history')}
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
