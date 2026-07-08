"use client";

import Link from "next/link";
import { useCallback, useState } from "react";
import { useTranslations } from "next-intl";
import { LoaderCircle, RefreshCw, Share2 } from "lucide-react";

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
import { userHasMinRole } from "@/lib/api-test-roles";
import {
  SHARE_STATUS_LABELS,
  type ShareGrant,
  type ShareGrantListResponse,
  type ShareRequest,
  type ShareRequestListResponse,
} from "@/lib/sharing-types";
import { cn } from "@/lib/utils";
import { LINK_HIGHLIGHT } from "@/lib/theme-highlights";

type SharingPanelProps = {
  initialRequests: ShareRequest[];
  initialGrants: ShareGrant[];
  userRoles: string[];
};

function statusBadgeClass(status: string): string {
  switch (status) {
    case "approved":
      return "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300";
    case "rejected":
      return "bg-rose-500/15 text-rose-700 dark:text-rose-300";
    case "revoked":
      return "bg-slate-500/15 text-slate-700 dark:text-slate-300";
    default:
      return "bg-amber-500/15 text-amber-800 dark:text-amber-200";
  }
}

function formatTimestamp(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleString();
}

export function SharingPanel({
  initialRequests,
  initialGrants,
  userRoles,
}: SharingPanelProps) {
  const [requests, setRequests] = useState(initialRequests);
  const [grants, setGrants] = useState(initialGrants);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [requesting, setRequesting] = useState(false);
  const t = useTranslations("sharing");
  const tc = useTranslations("common");
  const canDecide = userHasMinRole(userRoles, "operator");
  const canRequest = userHasMinRole(userRoles, "authenticated");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [reqRes, grantRes] = await Promise.all([
        fetch("/api/backend/api/sharing/requests", { cache: "no-store" }),
        fetch("/api/backend/api/sharing/grants", { cache: "no-store" }),
      ]);
      if (!reqRes.ok || !grantRes.ok) {
        throw new Error("Failed to load sharing data");
      }
      const reqPayload = (await reqRes.json()) as ShareRequestListResponse;
      const grantPayload = (await grantRes.json()) as ShareGrantListResponse;
      setRequests(reqPayload.requests);
      setGrants(grantPayload.grants);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("could_not_load"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  const createDemoRequest = useCallback(async () => {
    setRequesting(true);
    setError(null);
    try {
      const response = await fetch("/api/backend/api/sharing/requests", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dataset_id: "nestos-municipal-observations",
          consumer_pilot: "sandanski",
          purpose: "cross-border-research",
        }),
      });
      if (!response.ok) {
        throw new Error(await response.text());
      }
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("request_failed"));
    } finally {
      setRequesting(false);
    }
  }, [refresh, t]);

  return (
    <div className="space-y-6">
      <PageHeader title={t("page_title")} description={t("page_desc")} icon={Share2} />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{t("could_not_load")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <div className="flex flex-wrap gap-2">
        <Button variant="outline" size="sm" onClick={() => void refresh()} disabled={loading}>
          {loading ? <LoaderCircle className="mr-2 h-4 w-4 animate-spin" /> : <RefreshCw className="mr-2 h-4 w-4" />}
          {tc("refresh")}
        </Button>
        {canRequest ? (
          <Button size="sm" onClick={() => void createDemoRequest()} disabled={requesting}>
            {requesting ? <LoaderCircle className="mr-2 h-4 w-4 animate-spin" /> : null}
            {t("request_nestos_access")}
          </Button>
        ) : null}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{t("requests_title")}</CardTitle>
          <CardDescription>{t("requests_desc")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {requests.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("no_requests")}</p>
          ) : (
            requests.map((request) => (
              <div
                key={request.request_id}
                className="flex flex-col gap-2 rounded-lg border p-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="space-y-1">
                  <p className="font-medium">{request.dataset_id}</p>
                  <p className="text-sm text-muted-foreground">
                    {request.provider_pilot} → {request.consumer_pilot} · {request.purpose}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {formatTimestamp(request.created_at)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={cn(
                      "rounded-full px-2.5 py-0.5 text-xs font-medium",
                      statusBadgeClass(request.status),
                    )}
                  >
                    {SHARE_STATUS_LABELS[request.status] ?? request.status}
                  </span>
                  {canDecide && request.status === "pending" ? (
                    <Link
                      href={`/sharing/${request.request_id}`}
                      className={cn("text-sm font-medium", LINK_HIGHLIGHT)}
                    >
                      {t("review")}
                    </Link>
                  ) : null}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("grants_title")}</CardTitle>
          <CardDescription>{t("grants_desc")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {grants.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("no_grants")}</p>
          ) : (
            grants.map((grant) => (
              <div key={grant.grant_id} className="rounded-lg border p-4">
                <p className="font-medium">{grant.dataset_id}</p>
                <p className="text-sm text-muted-foreground">
                  {grant.provider_pilot} → {grant.consumer_pilot}
                </p>
                <p className="text-xs text-muted-foreground">
                  {t("expires")} {formatTimestamp(grant.expires_at)}
                </p>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
