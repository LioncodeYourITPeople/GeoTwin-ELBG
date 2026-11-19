"use client";

import { useCallback, useMemo, useState } from "react";
import Link from "next/link";
import { CalendarRange, LoaderCircle, Play, RefreshCw } from "lucide-react";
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  BACKFILL_SOURCE_OPTIONS,
  COVERAGE_ENTITY_TYPES,
  enqueueBackfill,
  fetchIngestionCoverage,
  type CoverageGap,
  type IngestionCoverageReport,
} from "@/lib/pipelines-coverage";
import { cn } from "@/lib/utils";

import { JobMonitor } from "./job-monitor";

const RANGE_PRESETS = [
  { id: "30d", days: 30, labelKey: "preset_last_30_days" as const },
  { id: "6m", days: 183, labelKey: "preset_last_6_months" as const },
  { id: "1y", days: 365, labelKey: "preset_last_1_year" as const },
  { id: "2y", days: 730, labelKey: "preset_last_2_years" as const },
] as const;

function rangeFromLookbackDays(days: number): { since: string; until: string } {
  const until = new Date();
  const since = new Date(until.getTime() - days * 24 * 60 * 60 * 1000);
  return {
    since: toDateTimeLocalValue(since),
    until: toDateTimeLocalValue(until),
  };
}

function defaultRange(): { since: string; until: string } {
  return rangeFromLookbackDays(30);
}

function toDateTimeLocalValue(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function localInputToIso(value: string): string {
  return new Date(value).toISOString();
}

function formatRange(iso: string): string {
  return new Date(iso).toLocaleString();
}

/** Backfill requires ``until`` < ``end``; extend through the last CAMS slot (12h). */
function gapToBackfillWindow(gap: CoverageGap): { until: string; end: string } {
  const end = new Date(gap.end);
  end.setUTCHours(end.getUTCHours() + 12);
  return { until: gap.start, end: end.toISOString() };
}

function RangePresets({
  activeId,
  onSelect,
}: {
  activeId: string | null;
  onSelect: (presetId: string, range: { since: string; until: string }) => void;
}) {
  const t = useTranslations("tools");
  return (
    <div className="space-y-2 md:col-span-2 xl:col-span-4">
      <p className="text-xs font-medium text-muted-foreground">{t("range_presets")}</p>
      <div className="flex flex-wrap gap-2">
        {RANGE_PRESETS.map((preset) => (
          <Button
            key={preset.id}
            type="button"
            size="sm"
            variant={activeId === preset.id ? "default" : "outline"}
            onClick={() => onSelect(preset.id, rangeFromLookbackDays(preset.days))}
          >
            {t(preset.labelKey)}
          </Button>
        ))}
      </div>
    </div>
  );
}

function TimelineStrip({ report }: { report: IngestionCoverageReport }) {
  if (!report.timeline.length) {
    return null;
  }
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-0.5">
        {report.timeline.map((point) => (
          <div
            key={point.at}
            title={`${formatRange(point.at)} · ${point.status}`}
            className={cn(
              "h-6 w-1.5 shrink-0 rounded-[1px]",
              point.status === "covered"
                ? "bg-emerald-500/80"
                : "bg-destructive/70",
            )}
          />
        ))}
      </div>
      <p className="text-xs text-muted-foreground">
        {formatRange(report.timeline[0].at)} →{" "}
        {formatRange(report.timeline[report.timeline.length - 1].at)}
      </p>
    </div>
  );
}

export function HistoryGapsTool() {
  const t = useTranslations("tools");
  const tc = useTranslations("common");
  const initial = useMemo(() => defaultRange(), []);
  const [entityType, setEntityType] = useState("AirQualityObserved");
  const [sinceInput, setSinceInput] = useState(initial.since);
  const [untilInput, setUntilInput] = useState(initial.until);
  const [coveragePresetId, setCoveragePresetId] = useState<string | null>("30d");
  const [pilotCase, setPilotCase] = useState("");
  const [report, setReport] = useState<IngestionCoverageReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [enqueueing, setEnqueueing] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [monitorJobId, setMonitorJobId] = useState<number | null>(null);

  const [customSources, setCustomSources] = useState<string[]>([
    "cams",
    "cams-weather",
  ]);
  const [customSince, setCustomSince] = useState(initial.since);
  const [customUntil, setCustomUntil] = useState(initial.until);
  const [customPresetId, setCustomPresetId] = useState<string | null>("30d");
  const [buildDataset, setBuildDataset] = useState(false);

  const applyCoveragePreset = useCallback((presetId: string, range: { since: string; until: string }) => {
    setCoveragePresetId(presetId);
    setSinceInput(range.since);
    setUntilInput(range.until);
  }, []);

  const applyCustomPreset = useCallback((presetId: string, range: { since: string; until: string }) => {
    setCustomPresetId(presetId);
    setCustomSince(range.since);
    setCustomUntil(range.until);
  }, []);

  const loadCoverage = useCallback(async () => {
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const data = await fetchIngestionCoverage({
        entity_type: entityType,
        since: localInputToIso(sinceInput),
        until: localInputToIso(untilInput),
        pilot_case: pilotCase.trim() || undefined,
      });
      setReport(data);
    } catch (err) {
      setReport(null);
      setError(err instanceof Error ? err.message : t("coverage_error"));
    } finally {
      setLoading(false);
    }
  }, [entityType, sinceInput, untilInput, pilotCase, t]);

  const runGapBackfill = useCallback(
    async (gap: CoverageGap) => {
      const key = `${gap.start}-${gap.end}`;
      setEnqueueing(key);
      setError(null);
      setSuccess(null);
      try {
        const sources =
          gap.suggested_sources.length > 0
            ? gap.suggested_sources
            : COVERAGE_ENTITY_TYPES.find((row) => row.id === entityType)?.source
              ? [COVERAGE_ENTITY_TYPES.find((row) => row.id === entityType)!.source]
              : ["cams"];
        const window = gapToBackfillWindow(gap);
        const result = await enqueueBackfill({
          until: window.until,
          end: window.end,
          sources,
          build_dataset: buildDataset,
        });
        setMonitorJobId(result.job_id);
        setSuccess(t("backfill_queued", { jobId: result.job_id }));
      } catch (err) {
        setError(err instanceof Error ? err.message : t("backfill_error"));
      } finally {
        setEnqueueing(null);
      }
    },
    [buildDataset, entityType, t],
  );

  const runCustomBackfill = useCallback(async () => {
    if (customSources.length === 0) {
      setError(t("backfill_sources_required"));
      return;
    }
    setEnqueueing("custom");
    setError(null);
    setSuccess(null);
    try {
      const result = await enqueueBackfill({
        until: localInputToIso(customSince),
        end: localInputToIso(customUntil),
        sources: customSources,
        build_dataset: buildDataset,
      });
      setMonitorJobId(result.job_id);
      setSuccess(t("backfill_queued", { jobId: result.job_id }));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("backfill_error"));
    } finally {
      setEnqueueing(null);
    }
  }, [buildDataset, customSince, customUntil, customSources, t]);

  const toggleSource = (id: string) => {
    setCustomSources((current) =>
      current.includes(id) ? current.filter((s) => s !== id) : [...current, id],
    );
  };

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <CalendarRange className="size-5 text-primary" aria-hidden />
            {t("gaps_title")}
          </CardTitle>
          <CardDescription>{t("gaps_description")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <div className="space-y-2">
              <Label htmlFor="coverage-entity">{t("entity_type")}</Label>
              <select
                id="coverage-entity"
                className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
                value={entityType}
                onChange={(event) => setEntityType(event.target.value)}
              >
                {COVERAGE_ENTITY_TYPES.map((row) => (
                  <option key={row.id} value={row.id}>
                    {row.id}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="coverage-since">{t("range_since")}</Label>
              <Input
                id="coverage-since"
                type="datetime-local"
                value={sinceInput}
                onChange={(event) => {
                  setCoveragePresetId(null);
                  setSinceInput(event.target.value);
                }}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="coverage-until">{t("range_until")}</Label>
              <Input
                id="coverage-until"
                type="datetime-local"
                value={untilInput}
                onChange={(event) => {
                  setCoveragePresetId(null);
                  setUntilInput(event.target.value);
                }}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="coverage-pilot">{t("pilot_case_optional")}</Label>
              <Input
                id="coverage-pilot"
                placeholder={t("pilot_case_placeholder")}
                value={pilotCase}
                onChange={(event) => setPilotCase(event.target.value)}
              />
            </div>
            <RangePresets activeId={coveragePresetId} onSelect={applyCoveragePreset} />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="button" onClick={() => void loadCoverage()} disabled={loading}>
              {loading ? (
                <LoaderCircle className="size-4 animate-spin" aria-hidden />
              ) : (
                <RefreshCw className="size-4" aria-hidden />
              )}
              {t("scan_gaps")}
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

          {report ? (
            <div className="space-y-4 border-t pt-4">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <p className="text-xs text-muted-foreground">{t("coverage_pct")}</p>
                  <p className="text-2xl font-semibold tabular-nums">
                    {report.coverage_pct.toFixed(1)}%
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">{t("expected_slots")}</p>
                  <p className="text-2xl font-semibold tabular-nums">{report.expected_slots}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">{t("covered_slots")}</p>
                  <p className="text-2xl font-semibold tabular-nums">{report.covered_slots}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">{t("missing_slots")}</p>
                  <p className="text-2xl font-semibold tabular-nums text-destructive">
                    {report.missing_slots}
                  </p>
                </div>
              </div>
              <TimelineStrip report={report} />
              {report.gaps.length ? (
                <div className="overflow-x-auto rounded-md border">
                  <table className="w-full min-w-[32rem] text-sm">
                    <thead className="bg-muted/50 text-left text-muted-foreground">
                      <tr>
                        <th className="px-3 py-2 font-medium">{t("gap_start")}</th>
                        <th className="px-3 py-2 font-medium">{t("gap_end")}</th>
                        <th className="px-3 py-2 font-medium">{t("gap_slots")}</th>
                        <th className="px-3 py-2 font-medium">{t("actions")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.gaps.map((gap) => {
                        const rowKey = `${gap.start}-${gap.end}`;
                        return (
                          <tr key={rowKey} className="border-t">
                            <td className="px-3 py-2 whitespace-nowrap">{formatRange(gap.start)}</td>
                            <td className="px-3 py-2 whitespace-nowrap">{formatRange(gap.end)}</td>
                            <td className="px-3 py-2 tabular-nums">{gap.missing_slots}</td>
                            <td className="px-3 py-2">
                              <Button
                                type="button"
                                size="sm"
                                variant="secondary"
                                disabled={enqueueing === rowKey}
                                onClick={() => void runGapBackfill(gap)}
                              >
                                {enqueueing === rowKey ? (
                                  <LoaderCircle className="size-3 animate-spin" aria-hidden />
                                ) : (
                                  <Play className="size-3" aria-hidden />
                                )}
                                {t("fill_gap")}
                              </Button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">{t("no_gaps_in_range")}</p>
              )}
            </div>
          ) : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">{t("custom_backfill_title")}</CardTitle>
          <CardDescription>{t("custom_backfill_description")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="custom-since">{t("range_since")}</Label>
              <Input
                id="custom-since"
                type="datetime-local"
                value={customSince}
                onChange={(event) => {
                  setCustomPresetId(null);
                  setCustomSince(event.target.value);
                }}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="custom-until">{t("range_until")}</Label>
              <Input
                id="custom-until"
                type="datetime-local"
                value={customUntil}
                onChange={(event) => {
                  setCustomPresetId(null);
                  setCustomUntil(event.target.value);
                }}
              />
            </div>
            <RangePresets activeId={customPresetId} onSelect={applyCustomPreset} />
          </div>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">{t("backfill_sources")}</legend>
            <div className="flex flex-wrap gap-3">
              {BACKFILL_SOURCE_OPTIONS.map((source) => (
                <label key={source.id} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={customSources.includes(source.id)}
                    onChange={() => toggleSource(source.id)}
                  />
                  {t(source.labelKey)}
                </label>
              ))}
            </div>
          </fieldset>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={buildDataset}
              onChange={(event) => setBuildDataset(event.target.checked)}
            />
            {t("backfill_build_dataset")}
          </label>
          <Button
            type="button"
            onClick={() => void runCustomBackfill()}
            disabled={enqueueing === "custom"}
          >
            {enqueueing === "custom" ? (
              <LoaderCircle className="size-4 animate-spin" aria-hidden />
            ) : (
              <Play className="size-4" aria-hidden />
            )}
            {t("run_custom_backfill")}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}