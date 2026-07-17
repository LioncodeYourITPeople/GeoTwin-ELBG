"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import {
  ArrowLeft,
  CircleAlert,
  ClipboardCheck,
  ExternalLink,
  LoaderCircle,
  Shield,
} from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { AiNoticeBanner } from "@/components/compliance/ai-notice-banner";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { PageHeader } from "@/components/page-header";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { userHasMinRole } from "@/lib/api-test-roles";
import {
  EU_AI_ACT_URL,
  PROPOSAL_STATUS_LABELS,
  SOURCE_TYPE_LABELS,
  type AuditEvent,
  type AuditTrailResponse,
  type ProposalComment,
  type ProposalDetail,
} from "@/lib/proposal-types";
import { cn } from "@/lib/utils";

type ProposalReviewPanelProps = {
  initialProposal: ProposalDetail;
  initialAudit: AuditEvent[];
  userRoles: string[];
  userSub: string;
};

function statusBadgeClass(status: string): string {
  switch (status) {
    case "approved":
      return "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300";
    case "adapted":
      return "bg-sky-500/15 text-sky-700 dark:text-sky-300";
    case "rejected":
      return "bg-rose-500/15 text-rose-700 dark:text-rose-300";
    case "under_review":
      return "bg-amber-500/15 text-amber-800 dark:text-amber-200";
    default:
      return "bg-slate-500/10 text-slate-700 dark:text-slate-300";
  }
}

function formatTimestamp(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleString();
}

function MetadataRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid grid-cols-[9rem_1fr] gap-2 text-sm">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="break-words">{value}</dd>
    </div>
  );
}

function SourcePayloadView({
  sourceType,
  payload,
}: {
  sourceType: string;
  payload: Record<string, unknown>;
}) {
  if (sourceType === "inference_alert") {
    return (
      <dl className="space-y-2">
        <MetadataRow label="Pollutant" value={String(payload.pollutant ?? "—")} />
        <MetadataRow label="Value" value={String(payload.value ?? "—")} />
        <MetadataRow label="Threshold" value={String(payload.threshold ?? "—")} />
        <MetadataRow label="Risk level" value={String(payload.risk_level ?? "—")} />
        <MetadataRow label="Municipality" value={String(payload.municipality ?? "—")} />
        <MetadataRow
          label="Location"
          value={`${payload.latitude ?? "—"}, ${payload.longitude ?? "—"}`}
        />
        <MetadataRow label="Observed at" value={String(payload.observed_at ?? "—")} />
      </dl>
    );
  }

  if (sourceType === "scenario_run") {
    const impacts = (payload.impacts as Record<string, unknown>[]) ?? [];
    return (
      <div className="space-y-4">
        <MetadataRow label="Scenario" value={String(payload.scenario_name ?? "—")} />
        {impacts.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="py-2 pr-3">Pilot</th>
                  <th className="py-2 pr-3">Horizon</th>
                  <th className="py-2 pr-3">Δ PM2.5</th>
                  <th className="py-2">Trend</th>
                </tr>
              </thead>
              <tbody>
                {impacts.map((row, index) => (
                  <tr key={index} className="border-b border-border/50">
                    <td className="py-2 pr-3">{String(row.pilot_case ?? "—")}</td>
                    <td className="py-2 pr-3">{String(row.horizon_hours ?? "—")}h</td>
                    <td className="py-2 pr-3">{String(row.delta_pm25 ?? "—")}</td>
                    <td className="py-2">{String(row.trend ?? "—")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">No impact estimates recorded.</p>
        )}
      </div>
    );
  }

  if (sourceType === "sensitivity_study") {
    const rankings = (payload.rankings as Record<string, unknown>[]) ?? [];
    return (
      <div className="space-y-4">
        <MetadataRow label="Study" value={String(payload.name ?? "—")} />
        {rankings.length > 0 ? (
          <ol className="list-decimal space-y-2 pl-5 text-sm">
            {rankings.map((row, index) => (
              <li key={index}>
                <span className="font-medium">{String(row.label ?? row.factor_id)}</span>
                {row.impact_pm25_pct != null ? (
                  <span className="text-muted-foreground">
                    {" "}
                    — {String(row.impact_pm25_pct)}% PM2.5 ({String(row.direction ?? "")})
                  </span>
                ) : null}
              </li>
            ))}
          </ol>
        ) : (
          <p className="text-sm text-muted-foreground">No rankings recorded.</p>
        )}
      </div>
    );
  }

  return (
    <pre className="overflow-x-auto rounded-md bg-muted/50 p-3 text-xs">
      {JSON.stringify(payload, null, 2)}
    </pre>
  );
}

export function ProposalReviewPanel({
  initialProposal,
  initialAudit,
  userRoles,
  userSub,
}: ProposalReviewPanelProps) {
  const [proposal, setProposal] = useState(initialProposal);
  const [audit, setAudit] = useState(initialAudit);
  const [commentBody, setCommentBody] = useState("");
  const [rationale, setRationale] = useState("");
  const [adaptNotes, setAdaptNotes] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const isOperator = userHasMinRole(userRoles, "operator");
  const isTerminal = ["approved", "adapted", "rejected"].includes(proposal.status);
  const t = useTranslations("proposals");
  const tCommon = useTranslations("common");
  const transparency = proposal.transparency ?? {};

  const refreshDetail = useCallback(async () => {
    const [detailRes, auditRes] = await Promise.all([
      fetch(`/api/backend/api/proposals/${proposal.proposal_id}`, { cache: "no-store" }),
      fetch(`/api/backend/api/proposals/${proposal.proposal_id}/audit`, {
        cache: "no-store",
      }),
    ]);
    if (!detailRes.ok) throw new Error(await detailRes.text());
    if (!auditRes.ok) throw new Error(await auditRes.text());
    const detail = (await detailRes.json()) as ProposalDetail;
    const auditPayload = (await auditRes.json()) as AuditTrailResponse;
    setProposal(detail);
    setAudit(auditPayload.events);
  }, [proposal.proposal_id]);

  const submitComment = async () => {
    if (!commentBody.trim()) return;
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const response = await fetch(
        `/api/backend/api/proposals/${proposal.proposal_id}/comments`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ body: commentBody.trim() }),
        },
      );
      if (!response.ok) throw new Error(await response.text());
      setCommentBody("");
      await refreshDetail();
      setSuccess("Comment added.");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("comment_failed"));
    } finally {
      setLoading(false);
    }
  };

  const submitDecision = async (action: "approve" | "adapt" | "reject") => {
    if (!rationale.trim()) {
      setError(t("rationale_required_error"));
      return;
    }
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const body: Record<string, unknown> = {
        action,
        rationale: rationale.trim(),
      };
      if (action === "adapt") {
        body.adapted_payload = {
          operator_notes: adaptNotes.trim(),
          original_summary: proposal.summary,
        };
      }
      const response = await fetch(
        `/api/backend/api/proposals/${proposal.proposal_id}/decide`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
      );
      if (!response.ok) throw new Error(await response.text());
      setRationale("");
      setAdaptNotes("");
      await refreshDetail();
      setSuccess(`Proposal ${action === "approve" ? "approved" : action === "adapt" ? "adapted" : "rejected"}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("decision_failed"));
    } finally {
      setLoading(false);
    }
  };

  const assignToSelf = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(
        `/api/backend/api/proposals/${proposal.proposal_id}/assign`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ assignee_sub: userSub }),
        },
      );
      if (!response.ok) throw new Error(await response.text());
      await refreshDetail();
      setSuccess("Assigned to you.");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("assignment_failed"));
    } finally {
      setLoading(false);
    }
  };

  const modelVersions = useMemo(() => {
    const versions = transparency.model_versions ?? {};
    return Object.entries(versions);
  }, [transparency.model_versions]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <Link
          href="/proposals"
          className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
        >
          <ArrowLeft className="size-4" />
          {t('back_to_proposals')}
        </Link>
        <span
          className={cn(
            "rounded-full px-2.5 py-0.5 text-xs font-medium",
            statusBadgeClass(proposal.status),
          )}
        >
          {PROPOSAL_STATUS_LABELS[proposal.status] ?? proposal.status}
        </span>
      </div>

      <PageHeader title={proposal.title} description={proposal.summary} icon={ClipboardCheck} />

      <AiNoticeBanner feature="proposals" variant="inline" className="px-1" />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{tCommon("error")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      {success ? (
        <Alert>
          <AlertTitle>{tCommon("success")}</AlertTitle>
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      ) : null}

      <Card className="border-amber-500/30 bg-amber-500/5">
        <CardHeader className="pb-2">
          <CardTitle className="flex items-center gap-2 text-base">
            <Shield className="size-4" />
            {t('eu_ai_act_title')}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <p className="font-medium">{transparency.disclaimer}</p>
          {transparency.disclaimer_el ? (
            <p className="text-muted-foreground">{transparency.disclaimer_el}</p>
          ) : null}
          <dl className="grid gap-2 sm:grid-cols-2">
            <MetadataRow
              label={t('ai_role')}
              value={transparency.ai_system_role ?? t('advisory')}
            />
            <MetadataRow
              label={t('risk_class')}
              value={transparency.risk_classification ?? t('limited_risk')}
            />
            <MetadataRow
              label={t('confidence')}
              value={transparency.confidence?.level ?? "—"}
            />
            {transparency.confidence?.intervals &&
            Array.isArray(transparency.confidence.intervals) &&
            transparency.confidence.intervals.length > 0 ? (
              <div className="sm:col-span-2">
                <p className="mb-1 text-muted-foreground">{t('confidence')} intervals</p>
                <ul className="text-sm">
                  {(transparency.confidence.intervals as Record<string, unknown>[]).map(
                    (iv, index) => (
                      <li key={index}>
                        {String(iv.label ?? iv.factor_id ?? "")}{" "}
                        {String(iv.metric ?? "")}: {String(iv.point ?? "—")}{" "}
                        ({Math.round(((iv.level as number) ?? 0.95) * 100)}% CI:{" "}
                        {String(iv.lower ?? "—")} to {String(iv.upper ?? "—")})
                      </li>
                    ),
                  )}
                </ul>
              </div>
            ) : null}
            <MetadataRow
              label={t('explainability')}
              value={
                transparency.explainability?.shap_available
                  ? transparency.explainability?.method ?? t('shap')
                  : t('not_available')
              }
            />
          </dl>
          {transparency.explainability?.shap_available &&
          Array.isArray(transparency.explainability.attributions) &&
          transparency.explainability.attributions.length > 0 ? (
            <div className="space-y-3">
              <p className="text-muted-foreground">{t('shap_attributions')}</p>
              {transparency.explainability.attributions.map((bundle, bundleIndex) => {
                const rows = (bundle.top_k ?? bundle.features ?? []).slice(0, 8);
                const maxAbs = Math.max(
                  ...rows.map((row) => Math.abs(Number(row.shap ?? 0))),
                  1e-9,
                );
                return (
                  <div key={`${bundle.model ?? "model"}-${bundleIndex}`} className="space-y-2">
                    <p className="text-sm font-medium">
                      {bundle.model ?? t('shap')}
                      {bundle.target ? ` · ${bundle.target}` : ""}
                      {bundle.pilot_case ? ` · ${bundle.pilot_case}` : ""}
                    </p>
                    <ul className="space-y-1.5">
                      {rows.map((row) => {
                        const shap = Number(row.shap ?? 0);
                        const width = Math.min(100, (Math.abs(shap) / maxAbs) * 100);
                        return (
                          <li key={`${row.name}-${shap}`} className="text-sm">
                            <div className="mb-0.5 flex justify-between gap-2">
                              <span className="truncate">{row.name ?? "—"}</span>
                              <span className="shrink-0 tabular-nums text-muted-foreground">
                                {shap >= 0 ? "+" : ""}
                                {shap.toFixed(3)}
                              </span>
                            </div>
                            <div className="h-1.5 overflow-hidden rounded bg-muted">
                              <div
                                className={`h-full rounded ${shap >= 0 ? "bg-amber-500" : "bg-sky-600"}`}
                                style={{ width: `${width}%` }}
                              />
                            </div>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                );
              })}
            </div>
          ) : null}
          {modelVersions.length > 0 ? (
            <div>
              <p className="mb-1 text-muted-foreground">{t('model_versions')}</p>
              <ul className="text-sm">
                {modelVersions.map(([key, value]) => (
                  <li key={key}>
                    {key}: {String(value)}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          <a
            href={EU_AI_ACT_URL}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-sm underline-offset-4 hover:underline"
          >
            {t('eu_ai_act_ref')}
            <ExternalLink className="size-3" />
          </a>
        </CardContent>
      </Card>

      <Tabs defaultValue="overview">
        <TabsList>
          <TabsTrigger value="overview">{t('tab_overview')}</TabsTrigger>
          <TabsTrigger value="output">{t('tab_output')}</TabsTrigger>
          <TabsTrigger value="comments">
            {t('tab_comments', { n: proposal.comments.length })}
          </TabsTrigger>
          <TabsTrigger value="audit">{t('tab_audit', { n: audit.length })}</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>{t('metadata')}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <MetadataRow
                label={t('source')}
                value={SOURCE_TYPE_LABELS[proposal.source_type] ?? proposal.source_type}
              />
              <MetadataRow label={t('pilot_case')} value={proposal.pilot_case} />
              <MetadataRow label={t('source_id')} value={proposal.source_id} />
              <MetadataRow label={t('created')} value={formatTimestamp(proposal.created_at)} />
              <MetadataRow
                label={t('assigned_to')}
                value={proposal.assigned_to ?? t('unassigned')}
              />
              {proposal.decided_by_name ? (
                <>
                  <MetadataRow label={t('decided_by')} value={proposal.decided_by_name} />
                  <MetadataRow
                    label={t('decided_at')}
                    value={formatTimestamp(proposal.decided_at)}
                  />
                  <MetadataRow
                    label={t('rationale')}
                    value={proposal.decision_rationale ?? "—"}
                  />
                </>
              ) : null}
            </CardContent>
          </Card>

          {!isTerminal && isOperator ? (
            <Card>
              <CardHeader>
                <CardTitle>{t('decision')}</CardTitle>
                <CardDescription>
                  {t('decision_desc', {
                    role: userRoles.includes("admin")
                      ? "admin"
                      : userRoles.includes("municipal-employee")
                        ? "municipal-employee"
                        : "researcher"
                  })}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={loading || proposal.assigned_to === userSub}
                  onClick={() => void assignToSelf()}
                >
                  {t('assign_to_me')}
                </Button>
                <div>
                  <label className="mb-1 block text-sm font-medium" htmlFor="rationale">
                    {t('rationale_required')}
                  </label>
                  <textarea
                    id="rationale"
                    className="min-h-24 w-full rounded-md border border-border bg-background px-3 py-2 text-sm focus-visible:border-ring focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
                    aria-required
                    aria-invalid={error === t("rationale_required_error") ? true : undefined}
                    aria-describedby={error === t("rationale_required_error") ? "rationale-error" : undefined}
                    value={rationale}
                    onChange={(e) => setRationale(e.target.value)}
                    placeholder={t('rationale_placeholder')}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-sm font-medium" htmlFor="adapt-notes">
                    {t('adaptation_notes')}
                  </label>
                  <textarea
                    id="adapt-notes"
                    className="min-h-20 w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
                    value={adaptNotes}
                    onChange={(e) => setAdaptNotes(e.target.value)}
                    placeholder={t('adaptation_placeholder')}
                  />
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    disabled={loading}
                    onClick={() => void submitDecision("approve")}
                  >
                    {loading ? <LoaderCircle className="size-4 animate-spin" /> : null}
                    {t('approve')}
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    disabled={loading}
                    onClick={() => void submitDecision("adapt")}
                  >
                    {t('adapt')}
                  </Button>
                  <Button
                    type="button"
                    variant="destructive"
                    disabled={loading}
                    onClick={() => void submitDecision("reject")}
                  >
                    {t('reject')}
                  </Button>
                </div>
              </CardContent>
            </Card>
          ) : !isOperator && !isTerminal ? (
            <Alert>
              <CircleAlert className="size-4" />
              <AlertTitle>{t('view_only')}</AlertTitle>
              <AlertDescription>
                {t('view_only_desc')}
              </AlertDescription>
            </Alert>
          ) : null}
        </TabsContent>

        <TabsContent value="output">
          <Card>
            <CardHeader>
              <CardTitle>{t('ai_snapshot')}</CardTitle>
              <CardDescription>{t('ai_snapshot_desc')}</CardDescription>
            </CardHeader>
            <CardContent>
              <SourcePayloadView
                sourceType={proposal.source_type}
                payload={proposal.source_payload}
              />
              {proposal.adapted_payload ? (
                <div className="mt-6 border-t pt-4">
                  <p className="mb-2 text-sm font-medium">{t('operator_adaptation')}</p>
                  <pre className="overflow-x-auto rounded-md bg-muted/50 p-3 text-xs">
                    {JSON.stringify(proposal.adapted_payload, null, 2)}
                  </pre>
                </div>
              ) : null}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="comments" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>{t('comment_thread')}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {proposal.comments.length === 0 ? (
                <p className="text-sm text-muted-foreground">{t('no_comments')}</p>
              ) : (
                <ul className="space-y-3">
                  {proposal.comments.map((comment: ProposalComment) => (
                    <li
                      key={comment.comment_id}
                      className="rounded-lg border border-border/70 px-3 py-2"
                    >
                      <p className="text-sm">{comment.body}</p>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {comment.author_name} · {formatTimestamp(comment.created_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
              {!isTerminal ? (
                <div className="space-y-2 border-t pt-4">
                  <textarea
                    className="min-h-20 w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
                    value={commentBody}
                    onChange={(e) => setCommentBody(e.target.value)}
                    placeholder={t('comment_placeholder')}
                  />
                  <Button
                    type="button"
                    size="sm"
                    disabled={loading || !commentBody.trim()}
                    onClick={() => void submitComment()}
                  >
                    {t('post_comment')}
                  </Button>
                </div>
              ) : null}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="audit">
          <Card>
            <CardHeader>
              <CardTitle>{t('audit_trail')}</CardTitle>
              <CardDescription>{t('audit_trail_desc')}</CardDescription>
            </CardHeader>
            <CardContent>
              {audit.length === 0 ? (
                <p className="text-sm text-muted-foreground">{t('no_audit_events')}</p>
              ) : (
                <ol className="relative space-y-4 border-l border-border pl-4">
                  {audit.map((event) => (
                    <li key={event.event_id} className="text-sm">
                      <p className="font-medium">{event.event_type.replace(/_/g, " ")}</p>
                      <p className="text-muted-foreground">
                        {event.actor_name ?? "system"} · {formatTimestamp(event.created_at)}
                      </p>
                      {Object.keys(event.payload).length > 0 ? (
                        <pre className="mt-1 overflow-x-auto rounded bg-muted/40 p-2 text-xs">
                          {JSON.stringify(event.payload, null, 2)}
                        </pre>
                      ) : null}
                    </li>
                  ))}
                </ol>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
