"use client";

import { useCallback, useMemo, useState } from "react";
import { BarChart3, LoaderCircle, Play } from "lucide-react";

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
import { FORECAST_HORIZONS, PILOT_CASES } from "@/lib/scenarios";
import type {
  FactorRanking,
  InterventionType,
  SensitivityStudyRequest,
  SensitivityStudyResponse,
} from "@/lib/scenario-types";
import { cn } from "@/lib/utils";

type SensitivityPanelProps = {
  interventionTypes: InterventionType[];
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

async function runSensitivityStudy(
  request: SensitivityStudyRequest,
): Promise<SensitivityStudyResponse> {
  const response = await fetch("/api/backend/api/ml/scenarios/sensitivity", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    cache: "no-store",
  });
  const raw = await response.text();
  if (!response.ok) {
    let message = raw;
    try {
      const parsed = JSON.parse(raw) as { detail?: string };
      message = parsed.detail ?? raw;
    } catch {
      // keep raw
    }
    throw new Error(message || `Sensitivity study failed (${response.status})`);
  }
  return JSON.parse(raw) as SensitivityStudyResponse;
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

export function SensitivityPanel({ interventionTypes }: SensitivityPanelProps) {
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
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<SensitivityStudyResponse | null>(null);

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
    selectedParams,
    studyName,
  ]);

  return (
    <div className="space-y-4">
      <Alert>
        <AlertTitle>Model-based sensitivity analysis</AlertTitle>
        <AlertDescription>
          Global analysis (Sobol) may take several minutes. Results show how
          each policy lever affects projected PM2.5 — use them to prioritise
          interventions, not as exact forecasts.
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
            <Button onClick={() => void handleRun()} disabled={loading}>
              {loading ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <Play className="size-4" />
              )}
              Run sensitivity study
            </Button>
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
    </div>
  );
}
