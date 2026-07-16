"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  BarChart3,
  ExternalLink,
  History,
  LoaderCircle,
  Play,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { AiNoticeBanner } from "@/components/compliance/ai-notice-banner";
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  fetchSensitivityCovariateReadiness,
  fetchSensitivityStudies,
  fetchSensitivityStudy,
  FORECAST_HORIZONS,
  PILOT_CASES,
  runSensitivityStudy,
} from "@/lib/scenarios";
import type {
  FactorRanking,
  ImpactInterval,
  InterventionType,
  OATCurve,
  QuantifiedImpact,
  SensitivityCovariateReadiness,
  SensitivityStudyRequest,
  SensitivityStudyResponse,
  SensitivityStudySummary,
} from "@/lib/scenario-types";
import { cn } from "@/lib/utils";
import {
  formatSensitivityPct,
  isNegligibleSensitivityImpact,
} from "@/lib/scenario-utils";

type SensitivityPanelProps = {
  interventionTypes: InterventionType[];
  initialStudies?: SensitivityStudySummary[];
  showPageHeader?: boolean;
  allowedPilots?: readonly string[];
};

const DEFAULT_SENSITIVITY_PARAMS = [
  { intervention_type: "traffic_reduction", param_key: "percent" },
  { intervention_type: "greening", param_key: "percent" },
  { intervention_type: "industrial_reduction", param_key: "percent" },
] as const;

const SENSITIVITY_PARAM_IDS = new Set(
  DEFAULT_SENSITIVITY_PARAMS.map((item) => `${item.intervention_type}.${item.param_key}`),
);

function sensitivityParamOptions(types: InterventionType[]) {
  return numericParamOptions(types).filter((item) => SENSITIVITY_PARAM_IDS.has(item.id));
}

function formatPct(value: number | null | undefined): string {
  return formatSensitivityPct(value);
}

function findCI(
  intervals: ImpactInterval[] | undefined,
  metric: string,
): ImpactInterval | undefined {
  return intervals?.find((iv) => iv.metric === metric);
}

function formatCILabel(ci: ImpactInterval | undefined): string {
  if (!ci) return "";
  const levelPct = Math.round(ci.level * 100);
  return `${levelPct}% CI: ${formatPct(ci.lower)} to ${formatPct(ci.upper)}`;
}

function formatPctWithCI(
  value: number | null | undefined,
  intervals: ImpactInterval[] | undefined,
): string {
  const base = formatPct(value);
  const ci = findCI(intervals, "delta_pm25_pct");
  if (!ci) return base;
  return `${base} [${formatPct(ci.lower)}, ${formatPct(ci.upper)}]`;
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
      return "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300";
    case "increases":
      return "bg-red-500/15 text-red-700 dark:text-red-300";
    default:
      return "bg-muted text-muted-foreground";
  }
}

function statusClass(status: string): string {
  switch (status) {
    case "success":
      return "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300";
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

function ciWhiskerStyle(
  ci: ImpactInterval,
  scaleMax: number,
): { left: string; width: string } {
  const lowerMag = Math.abs(ci.lower);
  const upperMag = Math.abs(ci.upper);
  const minMag = Math.min(lowerMag, upperMag);
  const maxMag = Math.max(lowerMag, upperMag);
  const left = (minMag / scaleMax) * 100;
  const width = Math.max(((maxMag - minMag) / scaleMax) * 100, 1);
  return {
    left: `${left}%`,
    width: `${width}%`,
  };
}

function TornadoChart({ rankings }: { rankings: FactorRanking[] }) {
  const t = useTranslations("scenarios");
  const maxImpact = useMemo(() => {
    const values = rankings.map((item) =>
      Math.abs(item.impact_pm25_pct ?? item.impact_pm25_abs),
    );
    return Math.max(...values, 0);
  }, [rankings]);

  if (maxImpact < 0.05) {
    return (
      <p className="text-sm text-muted-foreground">
        {t("negligible_lever_impacts")}
      </p>
    );
  }

  const scaleMax = Math.max(maxImpact, 1);

  return (
    <div className="space-y-3">
      {rankings.map((item) => {
        const magnitude = Math.abs(item.impact_pm25_pct ?? item.impact_pm25_abs);
        const width = isNegligibleSensitivityImpact(
          item.impact_pm25_pct,
          item.impact_pm25_abs,
        )
          ? 0
          : Math.max((magnitude / scaleMax) * 100, 4);
        const isReduction = item.direction === "reduces";
        const ci = findCI(item.impact_intervals ?? [], "delta_pm25_pct");
        const hasCI = ci !== undefined && (ci.n_samples ?? 0) >= 2;
        const whisker = hasCI && ci ? ciWhiskerStyle(ci, scaleMax) : null;
        return (
          <div key={item.factor_id} className="space-y-1">
            <div className="flex items-center justify-between text-sm">
              <span className="font-medium">{item.label}</span>
              <span className="text-muted-foreground">
                {formatPctWithCI(item.impact_pm25_pct, item.impact_intervals ?? [])}
              </span>
            </div>
            <div className="relative h-3 rounded-full bg-muted">
              {whisker ? (
                <div
                  className="absolute inset-y-0 rounded-full border-x-2 border-muted-foreground/80"
                  style={whisker}
                  aria-hidden="true"
                />
              ) : null}
              <div
                className={cn(
                  "relative h-3 rounded-full transition-all",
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
  const t = useTranslations("scenarios");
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
        aria-label={t('oat_curve_aria', { label: curve.label })}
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
  const t = useTranslations("scenarios");
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {impacts.map((impact) => {
        const ci = findCI(impact.impact_intervals ?? [], "delta_pm25_pct");
        return (
          <div
            key={impact.parameter}
            className="rounded-lg border border-border/60 bg-muted/30 p-3"
          >
            <p className="text-sm font-medium">{impact.label}</p>
            <p className="mt-1 text-2xl font-semibold tracking-tight">
              {formatPct(impact.relative_delta_pm25_pct)}
            </p>
            {ci ? (
              <p className="text-xs text-muted-foreground">{formatCILabel(ci)}</p>
            ) : (
              <p className="text-xs text-muted-foreground">—</p>
            )}
            <p className="text-xs text-muted-foreground">{t('pm25_at_percent', { value: impact.at_value })}</p>
            <p className="mt-2 text-xs text-muted-foreground">
              {t('absolute_deltas', { pm25: impact.absolute_delta_pm25.toFixed(2), no2: impact.absolute_delta_no2.toFixed(2) })}
            </p>
          </div>
        );
      })}
    </div>
  );
}

function leverReadyForParam(
  readiness: SensitivityCovariateReadiness | null,
  interventionType: string,
): boolean {
  if (!readiness) {
    return true;
  }
  const lever = readiness.levers.find((item) => item.lever_id === interventionType);
  return lever?.ready ?? true;
}

function leverRemediation(
  readiness: SensitivityCovariateReadiness | null,
  interventionType: string,
): string | null {
  if (!readiness) {
    return null;
  }
  const lever = readiness.levers.find((item) => item.lever_id === interventionType);
  if (!lever || lever.ready) {
    return null;
  }
  return lever.remediation;
}

export function SensitivityPanel({
  interventionTypes,
  initialStudies = [],
  showPageHeader = false,
  allowedPilots = PILOT_CASES,
}: SensitivityPanelProps) {
  const t = useTranslations("scenarios");
  const paramOptions = useMemo(
    () => sensitivityParamOptions(interventionTypes),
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
  const [covariateReadiness, setCovariateReadiness] =
    useState<SensitivityCovariateReadiness | null>(null);

  const refreshCovariateReadiness = useCallback(async () => {
    try {
      const payload = await fetchSensitivityCovariateReadiness();
      setCovariateReadiness(payload);
    } catch {
      // optional pre-flight check
    }
  }, []);

  useEffect(() => {
    // Intentional data fetch on mount; refreshCovariateReadiness is optional pre-flight.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refreshCovariateReadiness();
  }, [refreshCovariateReadiness]);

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
        pilot_cases: [...(allowedPilots.length > 0 ? allowedPilots : PILOT_CASES)],
        forecast_horizons_hours: [...FORECAST_HORIZONS],
      };

      const response = await runSensitivityStudy(payload);
      setResult(response);
      if (response.errors.length > 0) {
        setError(response.errors.join("; "));
      }
      await refreshStudies();
      await refreshCovariateReadiness();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sensitivity study failed");
    } finally {
      setLoading(false);
    }
  }, [
    allowedPilots,
    methodOat,
    methodSobol,
    oatSteps,
    paramOptions,
    referencePercent,
    refreshStudies,
    refreshCovariateReadiness,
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
      <AiNoticeBanner feature="sensitivity" />

      {showPageHeader ? (
        <PageHeader
          icon={BarChart3}
          title={t('sensitivity_title')}
          description={t('sensitivity_header_desc')}
        />
      ) : (
        <div className="flex items-center justify-between gap-3">
          <p className="text-sm text-muted-foreground">
            {t('sensitivity_hint')}
          </p>
          <Link
            href="/scenarios/sensitivity"
            className="inline-flex items-center gap-1 text-sm text-sky-700 hover:underline dark:text-sky-300"
          >
            {t('open_full_view')}
            <ExternalLink className="size-3.5" />
          </Link>
        </div>
      )}

      <Alert>
        <AlertTitle>{t('model_based_estimates')}</AlertTitle>
        <AlertDescription>
          {t('model_based_estimates_desc')}
        </AlertDescription>
      </Alert>

      {covariateReadiness && !covariateReadiness.all_ready ? (
        <Alert variant="destructive">
          <AlertTitle>{t('covariate_readiness_title')}</AlertTitle>
          <AlertDescription>
            {covariateReadiness.message ?? t('covariate_readiness_desc')}
          </AlertDescription>
        </Alert>
      ) : null}

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{t('study_failed')}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="border-border/70">
          <CardHeader>
            <CardTitle>{t('study_config')}</CardTitle>
            <CardDescription>
              {t('study_config_desc')}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="sensitivity-name">{t('study_name')}</Label>
              <Input
                id="sensitivity-name"
                value={studyName}
                onChange={(event) => setStudyName(event.target.value)}
              />
            </div>
            <div className="space-y-2">
            <Label htmlFor="reference-percent">{t('reference_intervention')}</Label>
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
            <Label htmlFor="oat-steps">{t('oat_steps')}</Label>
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
            <Label>{t('methods')}</Label>
            <div className="flex flex-wrap gap-4 text-sm">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={methodOat}
                  onChange={(event) => setMethodOat(event.target.checked)}
                />
                {t('oat_method')}
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={methodSobol}
                  onChange={(event) => setMethodSobol(event.target.checked)}
                />
                {t('sobol_method')}
              </label>
            </div>
          </div>
          <div className="space-y-2">
            <Label>{t('policy_params')}</Label>
              <div className="max-h-48 space-y-2 overflow-y-auto rounded-md border p-3">
                {paramOptions.map((item) => {
                  const ready = leverReadyForParam(
                    covariateReadiness,
                    item.intervention_type,
                  );
                  const remediation = leverRemediation(
                    covariateReadiness,
                    item.intervention_type,
                  );
                  return (
                    <div key={item.id} className="space-y-1">
                      <label
                        className={cn(
                          "flex items-center gap-2 text-sm",
                          !ready && "text-muted-foreground",
                        )}
                      >
                        <input
                          type="checkbox"
                          checked={selectedParams.has(item.id)}
                          disabled={!ready}
                          onChange={() => toggleParam(item.id)}
                        />
                        {item.label}
                        {!ready ? (
                          <span className="text-xs text-amber-700 dark:text-amber-300">
                            ({t('covariate_unavailable')})
                          </span>
                        ) : null}
                      </label>
                      {!ready && remediation ? (
                        <p className="pl-6 text-xs text-muted-foreground">{remediation}</p>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            </div>
            <Button onClick={() => void handleRun()} disabled={loading} className="w-full">
              {loading ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <Play className="size-4" />
              )}
              {loading ? t('running_study') : t('run_study')}
            </Button>
            {loading ? (
              <p className="text-xs text-muted-foreground">
                {t('sobol_warning')}
              </p>
            ) : null}
          </CardContent>
        </Card>

        <Card className="border-border/70">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BarChart3 className="size-5" />
              {t('key_findings')}
            </CardTitle>
            <CardDescription>
              {t('key_findings_desc')}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {!result ? (
              <p className="text-sm text-muted-foreground">
                {t('no_study_result')}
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

                {result.warnings.length > 0 ? (
                  <Alert>
                    <AlertTitle>{t('warnings')}</AlertTitle>
                    <AlertDescription>{result.warnings.join(" ")}</AlertDescription>
                  </Alert>
                ) : null}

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
            <CardTitle>{t('impact_at_reference')}</CardTitle>
            <CardDescription>
              {t('impact_at_reference_desc', { percent: referencePercent })}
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
            <CardTitle>{t('oat_response_curves')}</CardTitle>
            <CardDescription>
              {t('oat_response_curves_desc')}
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
            <CardTitle>{t('factor_ranking')}</CardTitle>
            <CardDescription>
              {t('factor_ranking_desc', { percent: referencePercent })}
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="pb-2 pr-4">{t('rank_hash')}</th>
                  <th className="pb-2 pr-4">{t('factor')}</th>
                  <th className="pb-2 pr-4">{t('pm25_change')}</th>
                  <th className="pb-2 pr-4">{t('ci_column')}</th>
                  <th className="pb-2 pr-4">{t('direction')}</th>
                  <th className="pb-2 pr-4">{t('variation_share')}</th>
                  <th className="pb-2">{t('confidence')}</th>
                </tr>
              </thead>
              <tbody>
                {result.rankings.map((row) => {
                  const ci = findCI(row.impact_intervals ?? [], "delta_pm25_pct");
                  const hasCI = ci !== undefined && (ci.n_samples ?? 0) >= 2;
                  return (
                    <tr key={row.factor_id} className="border-b border-border/50">
                      <td className="py-2 pr-4">{row.rank}</td>
                      <td className="py-2 pr-4 font-medium">{row.label}</td>
                      <td className="py-2 pr-4">{formatPct(row.impact_pm25_pct)}</td>
                      <td className="py-2 pr-4 text-xs text-muted-foreground">
                        {hasCI ? formatCILabel(ci) : t('ci_unavailable')}
                      </td>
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
                  );
                })}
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
              {t('study_history')}
            </CardTitle>
            <CardDescription>
              {t('study_history_desc')}
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="pb-2 pr-4">{t('name')}</th>
                  <th className="pb-2 pr-4">{t('status')}</th>
                  <th className="pb-2 pr-4">{t('methods')}</th>
                  <th className="pb-2 pr-4">{t('finished')}</th>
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
                          t('load')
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
