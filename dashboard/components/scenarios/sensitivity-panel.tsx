"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import {
  BarChart3,
  ExternalLink,
  History,
  LoaderCircle,
  Play,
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  fetchSensitivityStudies,
  fetchSensitivityStudy,
  FORECAST_HORIZONS,
  PILOT_CASES,
  runSensitivityStudy,
} from "@/lib/scenarios";
import type {
  FactorRanking,
  InterventionType,
  OATCurve,
  QuantifiedImpact,
  SensitivityStudyRequest,
  SensitivityStudyResponse,
  SensitivityStudySummary,
} from "@/lib/scenario-types";
import { cn } from "@/lib/utils";

type SensitivityPanelProps = {
  interventionTypes: InterventionType[];
  initialStudies?: SensitivityStudySummary[];
  showPageHeader?: boolean;
};

const DEFAULT_SENSITIVITY_PARAMS = [
  { intervention_type: "traffic_reduction", param_key: "percent" },
  { intervention_type: "greening", param_key: "percent" },
  { intervention_type: "industrial_reduction", param_key: "percent" },
] as const;

function formatPct(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(1)}%`;
}

function formatTimestamp(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  return new Date(value).toLocaleString();
}

function directionClass(direction: string): string {
  switch (direction) {
    case "reduces":
      return "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300";
    case "increases":
      return "bg-red-500/15 text-red-700 dark:text-red-300";
    default:
      return "bg-muted text-muted-foreground";
  }
}

function statusClass(status: string): string {
  switch (status) {
    case "success":
      return "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300";
    case "partial":
      return "bg-amber-500/15 text-amber-800 dark:text-amber-200";
    case "failed":
      return "bg-red-500/15 text-red-700 dark:text-red-300";
    default:
      return "bg-muted text-muted-foreground";
  }
}

function numericParamOptions(types: InterventionType[]) {
  return types.flatMap((item) =>
    Object.entries(item.params)
      .filter(([, schema]) => schema.type === "float")
      .map(([paramKey]) => ({
        id: `${item.type}.${paramKey}`,
        intervention_type: item.type,
        param_key: paramKey,
        label: `${item.label} (${paramKey})`,
      })),
  );
}

function TornadoChart({ rankings }: { rankings: FactorRanking[] }) {
  const maxImpact = useMemo(() => {
    const values = rankings.map((item) =>
      Math.abs(item.impact_pm25_pct ?? item.impact_pm25_abs),
    );
    return Math.max(...values, 1);
  }, [rankings]);

  return (
    <div className="space-y-3">
      {rankings.map((item) => {
        const magnitude = Math.abs(item.impact_pm25_pct ?? item.impact_pm25_abs);
        const width = Math.max((magnitude / maxImpact) * 100, 4);
        const isReduction = item.direction === "reduces";
        return (
          <div key={item.factor_id} className="space-y-1">
            <div className="flex items-center justify-between text-sm">
              <span className="font-medium">{item.label}</span>
              <span className="text-muted-foreground">
                {formatPct(item.impact_pm25_pct)}
              </span>
            </div>
            <div className="h-3 rounded-full bg-muted">
              <div
                className={cn(
                  "h-3 rounded-full transition-all",
                  isReduction ? "bg-emerald-500" : "bg-red-500",
                )}
                style={{ width: `${width}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function OATCurveChart({ curve }: { curve: OATCurve }) {
  const points = useMemo(() => {
    if (curve.values.length < 2) {
      return "";
    }
    const width = 280;
    const height = 80;
    const padding = 8;
    const minX = Math.min(...curve.values);
    const maxX = Math.max(...curve.values);
    const minY = Math.min(...curve.outputs);
    const maxY = Math.max(...curve.outputs);
    const spanX = maxX - minX || 1;
    const spanY = maxY - minY || 1;

    return curve.values
      .map((x, index) => {
        const y = curve.outputs[index];
        const px =
          padding + ((x - minX) / spanX) * (width - padding * 2);
        const py =
          height - padding - ((y - minY) / spanY) * (height - padding * 2);
        return `${px},${py}`;
      })
      .join(" ");
  }, [curve.outputs, curve.values]);

  return (
    <div className="rounded-lg border border-border/60 p-3">
      <p className="mb-2 text-sm font-medium">{curve.label}</p>
      <svg
        viewBox="0 0 280 80"
        className="h-20 w-full text-sky-600 dark:text-sky-400"
        role="img"
        aria-label={`OAT curve for ${curve.label}`}
      >
        <polyline
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          points={points}
        />
      </svg>
      <div className="mt-1 flex justify-between text-xs text-muted-foreground">
        <span>{curve.values[0]?.toFixed(0)}%</span>
        <span>{curve.values[curve.values.length - 1]?.toFixed(0)}%</span>
      </div>
    </div>
  );
}

function QuantifiedImpactGrid({ impacts }: { impacts: QuantifiedImpact[] }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {impacts.map((impact) => (
        <div
          key={impact.parameter}
          className="rounded-lg border border-border/60 bg-muted/30 p-3"
        >
          <p className="text-sm font-medium">{impact.label}</p>
          <p className="mt-1 text-2xl font-semibold tracking-tight">
            {formatPct(impact.relative_delta_pm25_pct)}
          </p>
          <p className="text-xs text-muted-foreground">PM2.5 at {impact.at_value}%</p>
          <p className="mt-2 text-xs text-muted-foreground">
            {impact.absolute_delta_pm25.toFixed(2)} µg/m³ · NO2{" "}
            {impact.absolute_delta_no2.toFixed(2)} µg/m³
          </p>
        </div>
      ))}
    </div>
  );
}

export function SensitivityPanel({
  interventionTypes,
  initialStudies = [],
  showPageHeader = false,
}: SensitivityPanelProps) {
  const paramOptions = useMemo(
    () => numericParamOptions(interventionTypes),
    [interventionTypes],
  );
  const defaultSelected = useMemo(
    () =>
      new Set(
        DEFAULT_SENSITIVITY_PARAMS.map(
          (item) => `${item.intervention_type}.${item.param_key}`,
        ),
      ),
    [],
  );

  const [studyName, setStudyName] = useState("Policy sensitivity study");
  const [referencePercent, setReferencePercent] = useState("20");
  const [oatSteps, setOatSteps] = useState("11");
  const [methodOat, setMethodOat] = useState(true);
  const [methodSobol, setMethodSobol] = useState(true);
  const [selectedParams, setSelectedParams] = useState<Set<string>>(defaultSelected);
  const [loading, setLoading] = useState(false);
  const [loadingStudyId, setLoadingStudyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<SensitivityStudyResponse | null>(null);
  const [studies, setStudies] = useState<SensitivityStudySummary[]>(initialStudies);

  const toggleParam = (id: string) => {
    setSelectedParams((current) => {
      const next = new Set(current);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const refreshStudies = useCallback(async () => {
    try {
      const payload = await fetchSensitivityStudies();
      setStudies(payload.studies);
    } catch {
      // history is optional
    }
  }, []);

  const handleRun = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const methods: string[] = [];
      if (methodOat) {
        methods.push("oat");
      }
      if (methodSobol) {
        methods.push("sobol");
      }
      if (methods.length === 0) {
        throw new Error("Select at least one analysis method.");
      }

      const parameters = paramOptions
        .filter((item) => selectedParams.has(item.id))
        .map((item) => ({
          intervention_type: item.intervention_type,
          param_key: item.param_key,
        }));

      if (parameters.length === 0) {
        throw new Error("Select at least one policy parameter.");
      }

      const payload: SensitivityStudyRequest = {
        name: studyName,
        parameters,
        methods,
        oat_steps: Number.parseInt(oatSteps, 10) || 11,
        sobol_samples: 128,
        reference_percent: Number.parseFloat(referencePercent) || 20,
        output_metric: "delta_pm25_pct",
        ranking_method: "combined",
        pilot_cases: [...PILOT_CASES],
        forecast_horizons_hours: [...FORECAST_HORIZONS],
      };

      const response = await runSensitivityStudy(payload);
      setResult(response);
      if (response.errors.length > 0) {
        setError(response.errors.join("; "));
      }
      await refreshStudies();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sensitivity study failed");
    } finally {
      setLoading(false);
    }
  }, [
    methodOat,
    methodSobol,
    oatSteps,
    paramOptions,
    referencePercent,
    refreshStudies,
    selectedParams,
    studyName,
  ]);

  const loadStudy = useCallback(async (studyId: string) => {
    setLoadingStudyId(studyId);
    setError(null);
    try {
      const response = await fetchSensitivityStudy(studyId);
      setResult(response);
      if (response.errors.length > 0) {
        setError(response.errors.join("; "));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load study");
    } finally {
      setLoadingStudyId(null);
    }
  }, []);

  return (
    <div className="space-y-6">
      {showPageHeader ? (
        <section className="space-y-2">
          <div className="flex items-center gap-3">
            <div className="flex size-10 items-center justify-center rounded-lg bg-violet-500/15 text-violet-700 dark:text-violet-300">
              <BarChart3 className="size-5" />
            </div>
            <div>
              <h1 className="page-title-accent text-3xl font-semibold tracking-tight">
                Policy sensitivity analysis
              </h1>
              <p className="text-muted-foreground">
                See which policy levers matter most and how much they change
                projected air quality.
              </p>
            </div>
          </div>
        </section>
      ) : (
        <div className="flex items-center justify-between gap-3">
          <p className="text-sm text-muted-foreground">
            Compare how strongly each policy parameter affects PM2.5 outcomes.
          </p>
          <Link
            href="/scenarios/sensitivity"
            className="inline-flex items-center gap-1 text-sm text-sky-700 hover:underline dark:text-sky-300"
          >
            Open full view
            <ExternalLink className="size-3.5" />
          </Link>
        </div>
      )}

      <Alert>
        <AlertTitle>Model-based estimates</AlertTitle>
        <AlertDescription>
          OAT sweeps vary one lever at a time; Sobol ranks global influence.
          Global analysis may take several minutes. Results help prioritise
          policies — they are not exact forecasts.
        </AlertDescription>
      </Alert>

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>Study failed</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="border-border/70">
          <CardHeader>
            <CardTitle>Study configuration</CardTitle>
            <CardDescription>
              Choose policy levers and reference intervention level for impact
              estimates.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="sensitivity-name">Study name</Label>
              <Input
                id="sensitivity-name"
                value={studyName}
                onChange={(event) => setStudyName(event.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="reference-percent">Reference intervention (%)</Label>
              <Input
                id="reference-percent"
                type="number"
                min={0}
                max={100}
                value={referencePercent}
                onChange={(event) => setReferencePercent(event.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="oat-steps">OAT sweep steps</Label>
              <Input
                id="oat-steps"
                type="number"
                min={3}
                max={25}
                value={oatSteps}
                onChange={(event) => setOatSteps(event.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label>Methods</Label>
              <div className="flex flex-wrap gap-4 text-sm">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={methodOat}
                    onChange={(event) => setMethodOat(event.target.checked)}
                  />
                  One-at-a-time (OAT)
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={methodSobol}
                    onChange={(event) => setMethodSobol(event.target.checked)}
                  />
                  Global (Sobol)
                </label>
              </div>
            </div>
            <div className="space-y-2">
              <Label>Policy parameters</Label>
              <div className="max-h-48 space-y-2 overflow-y-auto rounded-md border p-3">
                {paramOptions.map((item) => (
                  <label key={item.id} className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={selectedParams.has(item.id)}
                      onChange={() => toggleParam(item.id)}
                    />
                    {item.label}
                  </label>
                ))}
              </div>
            </div>
            <Button onClick={() => void handleRun()} disabled={loading} className="w-full">
              {loading ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <Play className="size-4" />
              )}
              {loading ? "Running study…" : "Run sensitivity study"}
            </Button>
            {loading ? (
              <p className="text-xs text-muted-foreground">
                Sobol analysis can take a few minutes. Keep this tab open.
              </p>
            ) : null}
          </CardContent>
        </Card>

        <Card className="border-border/70">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BarChart3 className="size-5" />
              Key findings
            </CardTitle>
            <CardDescription>
              Ranked policy levers by projected air-quality impact.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {!result ? (
              <p className="text-sm text-muted-foreground">
                Run a study to see which policy levers matter most.
              </p>
            ) : (
              <>
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span
                    className={cn(
                      "rounded-full px-2 py-0.5 text-xs font-medium capitalize",
                      statusClass(result.status),
                    )}
                  >
                    {result.status}
                  </span>
                  <span className="text-muted-foreground">
                    {formatTimestamp(result.finished_at ?? result.started_at)}
                  </span>
                </div>

                {result.summary ? (
                  <div className="space-y-2 rounded-lg bg-muted/50 p-4">
                    <p className="font-medium">{result.summary.headline}</p>
                    <ul className="list-inside list-disc space-y-1 text-sm text-muted-foreground">
                      {result.summary.bullets.map((bullet) => (
                        <li key={bullet}>{bullet}</li>
                      ))}
                    </ul>
                    <p className="text-xs text-muted-foreground">
                      {result.summary.caveat}
                    </p>
                  </div>
                ) : null}

                {result.rankings.length > 0 ? (
                  <TornadoChart rankings={result.rankings} />
                ) : null}
              </>
            )}
          </CardContent>
        </Card>
      </div>

      {result && result.quantified_impacts.length > 0 ? (
        <Card className="border-border/70">
          <CardHeader>
            <CardTitle>Impact at reference level</CardTitle>
            <CardDescription>
              Estimated pollution change at {referencePercent}% intervention for
              each policy lever.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <QuantifiedImpactGrid impacts={result.quantified_impacts} />
          </CardContent>
        </Card>
      ) : null}

      {result?.oat_result?.curves.length ? (
        <Card className="border-border/70">
          <CardHeader>
            <CardTitle>One-at-a-time response curves</CardTitle>
            <CardDescription>
              How projected PM2.5 changes as each parameter is swept from minimum
              to maximum.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {result.oat_result.curves.map((curve) => (
              <OATCurveChart key={curve.parameter} curve={curve} />
            ))}
          </CardContent>
        </Card>
      ) : null}

      {result && result.rankings.length > 0 ? (
        <Card className="border-border/70">
          <CardHeader>
            <CardTitle>Factor ranking</CardTitle>
            <CardDescription>
              Impact at {referencePercent}% intervention level, ordered by
              influence on PM2.5.
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="pb-2 pr-4">#</th>
                  <th className="pb-2 pr-4">Factor</th>
                  <th className="pb-2 pr-4">PM2.5 change</th>
                  <th className="pb-2 pr-4">Direction</th>
                  <th className="pb-2 pr-4">Variation share</th>
                  <th className="pb-2">Confidence</th>
                </tr>
              </thead>
              <tbody>
                {result.rankings.map((row) => (
                  <tr key={row.factor_id} className="border-b border-border/50">
                    <td className="py-2 pr-4">{row.rank}</td>
                    <td className="py-2 pr-4 font-medium">{row.label}</td>
                    <td className="py-2 pr-4">{formatPct(row.impact_pm25_pct)}</td>
                    <td className="py-2 pr-4">
                      <span
                        className={cn(
                          "rounded-full px-2 py-0.5 text-xs font-medium",
                          directionClass(row.direction),
                        )}
                      >
                        {row.direction}
                      </span>
                    </td>
                    <td className="py-2 pr-4">
                      {row.importance_share_pct !== null &&
                      row.importance_share_pct !== undefined
                        ? `${row.importance_share_pct.toFixed(0)}%`
                        : "—"}
                    </td>
                    <td className="py-2 capitalize">{row.confidence}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      ) : null}

      {showPageHeader && studies.length > 0 ? (
        <Card className="border-border/70">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <History className="size-5" />
              Study history
            </CardTitle>
            <CardDescription>
              Reload a previous sensitivity study saved on the server.
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="pb-2 pr-4">Name</th>
                  <th className="pb-2 pr-4">Status</th>
                  <th className="pb-2 pr-4">Methods</th>
                  <th className="pb-2 pr-4">Finished</th>
                  <th className="pb-2" />
                </tr>
              </thead>
              <tbody>
                {studies.map((study) => (
                  <tr key={study.study_id} className="border-b border-border/50">
                    <td className="py-2 pr-4">
                      <div className="font-medium">{study.name}</div>
                      {study.headline ? (
                        <div className="text-xs text-muted-foreground line-clamp-1">
                          {study.headline}
                        </div>
                      ) : null}
                    </td>
                    <td className="py-2 pr-4">
                      <span
                        className={cn(
                          "rounded-full px-2 py-0.5 text-xs font-medium capitalize",
                          statusClass(study.status),
                        )}
                      >
                        {study.status}
                      </span>
                    </td>
                    <td className="py-2 pr-4">{study.methods.join(", ")}</td>
                    <td className="py-2 pr-4">{formatTimestamp(study.finished_at)}</td>
                    <td className="py-2 text-right">
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={loadingStudyId === study.study_id}
                        onClick={() => void loadStudy(study.study_id)}
                      >
                        {loadingStudyId === study.study_id ? (
                          <LoaderCircle className="size-4 animate-spin" />
                        ) : (
                          "Load"
                        )}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
