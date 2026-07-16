"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { AiNoticeBanner } from "@/components/compliance/ai-notice-banner";
import { ClipboardCheck, LoaderCircle, RefreshCw } from "lucide-react";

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
import {
  PROPOSAL_STATUS_LABELS,
  SOURCE_TYPE_LABELS,
  type Proposal,
  type ProposalListResponse,
  type SeedProposalsResponse,
} from "@/lib/proposal-types";
import { userHasMinRole } from "@/lib/api-test-roles";
import { cn } from "@/lib/utils";
import { FilterSelect } from "@/components/ui/filter-select";
import { LINK_HIGHLIGHT, SELECTED_LIST_ITEM } from "@/lib/theme-highlights";

type ProposalsPanelProps = {
  initialProposals: Proposal[];
  userRoles: string[];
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

export function ProposalsPanel({
  initialProposals,
  userRoles,
}: ProposalsPanelProps) {
  const [proposals, setProposals] = useState(initialProposals);
  const [statusFilter, setStatusFilter] = useState("all");
  const [sourceFilter, setSourceFilter] = useState("all");
  const [pilotFilter, setPilotFilter] = useState("all");
  const [loading, setLoading] = useState(false);
  const [seeding, setSeeding] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [seedMessage, setSeedMessage] = useState<string | null>(null);
  const t = useTranslations("proposals");
  const tc = useTranslations("common");
  const isOperator = userHasMinRole(userRoles, "operator");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (statusFilter !== "all") params.set("status", statusFilter);
      if (sourceFilter !== "all") params.set("source_type", sourceFilter);
      if (pilotFilter !== "all") params.set("pilot_case", pilotFilter);
      const query = params.toString();
      const response = await fetch(
        `/api/backend/api/proposals${query ? `?${query}` : ""}`,
        { cache: "no-store" },
      );
      if (!response.ok) {
        throw new Error(await response.text());
      }
      const payload = (await response.json()) as ProposalListResponse;
      setProposals(payload.proposals);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load proposals");
    } finally {
      setLoading(false);
    }
  }, [pilotFilter, sourceFilter, statusFilter]);

  const seedDemoProposals = useCallback(
    async (fresh: boolean) => {
      setSeeding(true);
      setError(null);
      setSeedMessage(null);
      try {
        const response = await fetch("/api/backend/api/proposals/seed", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ fresh }),
          cache: "no-store",
        });
        if (!response.ok) {
          throw new Error(await response.text());
        }
        const payload = (await response.json()) as SeedProposalsResponse;
        const createdCount = payload.created.length;
        const skippedCount = payload.skipped_source_ids.length;
        if (createdCount > 0) {
          setSeedMessage(
            `Created ${createdCount} demo proposal(s) covering risk alerts, scenarios, and sensitivity studies.`,
          );
        } else if (skippedCount > 0) {
          setSeedMessage(
            "Demo proposals already exist. Use “Seed fresh demos” to add another set.",
          );
        } else {
          setSeedMessage("No demo proposals were created.");
        }
        await refresh();
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to seed demo proposals");
      } finally {
        setSeeding(false);
      }
    },
    [refresh],
  );

  const filtered = useMemo(() => proposals, [proposals]);

  return (
    <div className="space-y-6">
      <PageHeader
        title={t('page_title')}
        description={t('page_desc')}
        icon={ClipboardCheck}
      />

      <AiNoticeBanner feature="proposals" />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{t('could_not_load')}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {seedMessage ? (
        <Alert>
          <AlertTitle>Demo proposals</AlertTitle>
          <AlertDescription>{seedMessage}</AlertDescription>
        </Alert>
      ) : null}

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
          <div>
            <CardTitle>{t('review_queue')}</CardTitle>
            <CardDescription>
              {t('review_queue_desc')}
            </CardDescription>
          </div>
          <div className="flex flex-wrap gap-2">
            {isOperator ? (
              <>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={seeding || loading}
                  onClick={() => void seedDemoProposals(false)}
                >
                  {seeding ? (
                    <LoaderCircle className="size-4 animate-spin" />
                  ) : null}
                  {t('seed_demo')}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={seeding || loading}
                  onClick={() => void seedDemoProposals(true)}
                >
                  {t('seed_fresh')}
                </Button>
              </>
            ) : null}
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void refresh()}
              disabled={loading || seeding}
            >
              {loading ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <RefreshCw className="size-4" />
              )}
              {tc('refresh')}
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <FilterSelect
              label={t("filter_status")}
              className="rounded-md border border-border bg-background px-2 py-1 text-sm"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="all">{t('all_statuses')}</option>
              {Object.entries(PROPOSAL_STATUS_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </FilterSelect>
            <FilterSelect
              label={t("filter_source")}
              className="rounded-md border border-border bg-background px-2 py-1 text-sm"
              value={sourceFilter}
              onChange={(e) => setSourceFilter(e.target.value)}
            >
              <option value="all">{t('all_sources')}</option>
              {Object.entries(SOURCE_TYPE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </FilterSelect>
            <FilterSelect
              label={t("filter_pilot")}
              className="rounded-md border border-border bg-background px-2 py-1 text-sm"
              value={pilotFilter}
              onChange={(e) => setPilotFilter(e.target.value)}
            >
              <option value="all">{t('all_pilots')}</option>
              <option value="nestos">{t('pilot_nestos')}</option>
              <option value="sandanski">{t('pilot_sandanski')}</option>
              <option value="cross-border">{t('pilot_cross_border')}</option>
            </FilterSelect>
            <Button type="button" size="sm" variant="secondary" onClick={() => void refresh()}>
              {t('apply_filters')}
            </Button>
          </div>

          {filtered.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t('no_match')}</p>
          ) : (
            <ul className="space-y-2">
              {filtered.map((proposal) => (
                <li key={proposal.proposal_id}>
                  <Link
                    href={`/proposals/${proposal.proposal_id}`}
                    className={cn(
                      "block rounded-lg border px-4 py-3 transition-colors hover:bg-muted/50",
                      SELECTED_LIST_ITEM.replace("border-primary", "border-border/70"),
                    )}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0 flex-1">
                        <p className="font-medium leading-snug">{proposal.title}</p>
                        <p className="mt-1 text-sm text-muted-foreground line-clamp-2">
                          {proposal.summary}
                        </p>
                        <p className="mt-2 text-xs text-muted-foreground">
                          {SOURCE_TYPE_LABELS[proposal.source_type] ?? proposal.source_type}
                          {" · "}
                          {proposal.pilot_case}
                          {" · "}
                          {formatTimestamp(proposal.created_at)}
                        </p>
                      </div>
                      <span
                        className={cn(
                          "shrink-0 rounded-full px-2 py-0.5 text-xs font-medium",
                          statusBadgeClass(proposal.status),
                        )}
                      >
                        {PROPOSAL_STATUS_LABELS[proposal.status] ?? proposal.status}
                      </span>
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          )}

          <p className="text-xs text-muted-foreground">
            Need help? See{" "}
            <a
              href="https://artificialintelligenceact.eu/the-act/"
              className={LINK_HIGHLIGHT}
              target="_blank"
              rel="noreferrer"
            >
              EU AI Act
            </a>{" "}
            transparency requirements for limited-risk AI systems.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
