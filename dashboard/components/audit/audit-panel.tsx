"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { LoaderCircle, RefreshCw, ScrollText } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { PageHeader } from "@/components/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { fetchAccessAudit, fetchSharingAudit } from "@/lib/audit";
import type { SecurityAuditEvent, ShareAuditEvent } from "@/lib/audit-types";
import { stringifyForDisplay } from "@/lib/format-data-path";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 50;

function formatTime(value: string): string {
  return new Date(value).toLocaleString();
}

function statusClass(code: number): string {
  if (code >= 500) {
    return "border-red-500/40 bg-red-500/10 text-red-800 dark:text-red-300";
  }
  if (code >= 400) {
    return "border-amber-500/40 bg-amber-500/10 text-amber-900 dark:text-amber-200";
  }
  return "border-emerald-500/40 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300";
}

function AccessAuditTable({ items }: { items: SecurityAuditEvent[] }) {
  const t = useTranslations("audit");

  if (items.length === 0) {
    return <p className="py-8 text-center text-sm text-muted-foreground">{t("access_empty")}</p>;
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-border/70">
      <table className="w-full min-w-[880px] text-left text-sm">
        <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
          <tr>
            <th className="px-3 py-2">{t("col_time")}</th>
            <th className="px-3 py-2">{t("col_method")}</th>
            <th className="px-3 py-2">{t("col_path")}</th>
            <th className="px-3 py-2">{t("col_status")}</th>
            <th className="px-3 py-2">{t("col_duration")}</th>
            <th className="px-3 py-2">{t("col_pilot")}</th>
            <th className="px-3 py-2">{t("col_actor_hash")}</th>
          </tr>
        </thead>
        <tbody>
          {items.map((row) => (
            <tr key={row.event_id} className="border-t border-border/60">
              <td className="px-3 py-2 text-xs text-muted-foreground whitespace-nowrap">
                {formatTime(row.created_at)}
              </td>
              <td className="px-3 py-2 font-mono text-xs">{row.method}</td>
              <td className="px-3 py-2 font-mono text-xs break-all">{row.path}</td>
              <td className="px-3 py-2">
                <span
                  className={cn(
                    "rounded-md border px-2 py-0.5 text-xs font-medium",
                    statusClass(row.status_code),
                  )}
                >
                  {row.status_code}
                </span>
              </td>
              <td className="px-3 py-2 font-mono text-xs tabular-nums">
                {Math.round(row.duration_ms)} ms
              </td>
              <td className="px-3 py-2 text-xs text-muted-foreground">
                {row.pilot_scope ?? "—"}
              </td>
              <td className="px-3 py-2 font-mono text-[10px] text-muted-foreground break-all">
                {row.actor_sub_hash ?? "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SharingAuditList({ events }: { events: ShareAuditEvent[] }) {
  const t = useTranslations("audit");

  if (events.length === 0) {
    return (
      <p className="py-8 text-center text-sm text-muted-foreground">{t("sharing_empty")}</p>
    );
  }

  return (
    <ol className="space-y-3">
      {events.map((event) => (
        <li
          key={event.event_id}
          className="rounded-lg border border-border/70 bg-card/40 px-4 py-3 text-sm"
        >
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <p className="font-medium">{event.event_type.replace(/_/g, " ")}</p>
            <p className="text-xs text-muted-foreground">{formatTime(event.created_at)}</p>
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            {event.actor_name ?? event.actor_sub ?? t("actor_system")}
            {event.request_id ? (
              <>
                {" · "}
                <Link
                  href={`/sharing/${encodeURIComponent(event.request_id)}`}
                  className={cn(buttonVariants({ variant: "link", size: "sm" }), "h-auto px-0")}
                >
                  {t("request_link", { id: event.request_id.slice(0, 8) })}
                </Link>
              </>
            ) : null}
            {event.grant_id ? (
              <span className="ml-1 font-mono">· grant {event.grant_id.slice(0, 8)}…</span>
            ) : null}
          </p>
          {Object.keys(event.payload).length > 0 ? (
            <pre className="mt-2 max-h-48 overflow-auto rounded-md bg-muted/40 p-2 text-xs">
              {stringifyForDisplay(event.payload)}
            </pre>
          ) : null}
        </li>
      ))}
    </ol>
  );
}

export function AuditPanel() {
  const t = useTranslations("audit");
  const tc = useTranslations("common");
  const [tab, setTab] = useState<"access" | "sharing">("access");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const [accessItems, setAccessItems] = useState<SecurityAuditEvent[]>([]);
  const [accessTotal, setAccessTotal] = useState(0);
  const [accessOffset, setAccessOffset] = useState(0);
  const [actorHash, setActorHash] = useState("");
  const [since, setSince] = useState("");
  const [until, setUntil] = useState("");

  const [sharingEvents, setSharingEvents] = useState<ShareAuditEvent[]>([]);
  const [sharingTotal, setSharingTotal] = useState(0);
  const [requestId, setRequestId] = useState("");

  const loadAccess = useCallback(async () => {
    setLoading(true);
    try {
      const sinceIso = since ? new Date(since).toISOString() : undefined;
      const untilIso = until ? new Date(until).toISOString() : undefined;
      const data = await fetchAccessAudit({
        limit: PAGE_SIZE,
        offset: accessOffset,
        actorSubHash: actorHash.trim() || undefined,
        since: sinceIso,
        until: untilIso,
      });
      setAccessItems(data.items);
      setAccessTotal(data.total);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, [accessOffset, actorHash, since, until]);

  const loadSharing = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchSharingAudit({
        limit: 100,
        requestId: requestId.trim() || undefined,
      });
      setSharingEvents(data.events);
      setSharingTotal(data.total);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, [requestId]);

  useEffect(() => {
    if (tab === "access") {
      // Intentional fetch when the tab or filters change; the loader sets loading.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      void loadAccess();
    } else {
      void loadSharing();
    }
  }, [tab, loadAccess, loadSharing]);

  const accessPage = Math.floor(accessOffset / PAGE_SIZE) + 1;
  const accessPages = Math.max(1, Math.ceil(accessTotal / PAGE_SIZE));
  const canPrevAccess = accessOffset > 0;
  const canNextAccess = accessOffset + PAGE_SIZE < accessTotal;

  return (
    <div className="space-y-6">
      <PageHeader
        icon={ScrollText}
        title={t("page_title")}
        description={t("page_desc")}
        actions={
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={loading}
            onClick={() => (tab === "access" ? void loadAccess() : void loadSharing())}
          >
            <RefreshCw className={cn("size-4", loading && "animate-spin")} />
            {tc("refresh")}
          </Button>
        }
      />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{tc("error")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <Tabs
        value={tab}
        onValueChange={(value) => {
          setTab(value === "sharing" ? "sharing" : "access");
          setAccessOffset(0);
        }}
      >
        <TabsList>
          <TabsTrigger value="access">{t("tab_access")}</TabsTrigger>
          <TabsTrigger value="sharing">{t("tab_sharing")}</TabsTrigger>
        </TabsList>

        <TabsContent value="access" className="mt-4 space-y-4">
          <p className="text-sm text-muted-foreground">{t("access_desc")}</p>
          <div className="flex flex-wrap items-end gap-3 rounded-lg border border-border/70 bg-card/40 p-4">
            <label className="flex flex-col gap-1 text-xs">
              <span className="text-muted-foreground">{t("filter_actor_hash")}</span>
              <input
                className="rounded-md border border-border bg-background px-2 py-1.5 font-mono text-xs"
                value={actorHash}
                onChange={(e) => setActorHash(e.target.value)}
                placeholder={t("filter_actor_hash_placeholder")}
              />
            </label>
            <label className="flex flex-col gap-1 text-xs">
              <span className="text-muted-foreground">{t("filter_since")}</span>
              <input
                type="datetime-local"
                className="rounded-md border border-border bg-background px-2 py-1.5 text-xs"
                value={since}
                onChange={(e) => setSince(e.target.value)}
              />
            </label>
            <label className="flex flex-col gap-1 text-xs">
              <span className="text-muted-foreground">{t("filter_until")}</span>
              <input
                type="datetime-local"
                className="rounded-md border border-border bg-background px-2 py-1.5 text-xs"
                value={until}
                onChange={(e) => setUntil(e.target.value)}
              />
            </label>
            <Button
              type="button"
              size="sm"
              onClick={() => {
                setAccessOffset(0);
                void loadAccess();
              }}
            >
              {t("apply_filters")}
            </Button>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
            <span>{t("showing_access", { count: accessItems.length, total: accessTotal })}</span>
            <h3 className="flex gap-2">
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={!canPrevAccess || loading}
                onClick={() => setAccessOffset((o) => Math.max(0, o - PAGE_SIZE))}
              >
                {t("prev_page")}
              </Button>
              <span className="self-center tabular-nums">
                {t("page_of", { page: accessPage, pages: accessPages })}
              </span>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={!canNextAccess || loading}
                onClick={() => setAccessOffset((o) => o + PAGE_SIZE)}
              >
                {t("next_page")}
              </Button>
            </h3>
          </div>
          {loading && accessItems.length === 0 ? (
            <LoaderCircle className="mx-auto size-6 animate-spin text-muted-foreground" />
          ) : (
            <AccessAuditTable items={accessItems} />
          )}
        </TabsContent>

        <TabsContent value="sharing" className="mt-4 space-y-4">
          <p className="text-sm text-muted-foreground">{t("sharing_desc")}</p>
          <div className="flex flex-wrap items-end gap-3 rounded-lg border border-border/70 bg-card/40 p-4">
            <label className="flex min-w-[240px] flex-1 flex-col gap-1 text-xs">
              <span className="text-muted-foreground">{t("filter_request_id")}</span>
              <input
                className="rounded-md border border-border bg-background px-2 py-1.5 font-mono text-xs"
                value={requestId}
                onChange={(e) => setRequestId(e.target.value)}
                placeholder={t("filter_request_id_placeholder")}
              />
            </label>
            <Button type="button" size="sm" onClick={() => void loadSharing()}>
              {t("apply_filters")}
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">
            {t("showing_sharing", { count: sharingEvents.length, total: sharingTotal })}
          </p>
          {loading && sharingEvents.length === 0 ? (
            <LoaderCircle className="mx-auto size-6 animate-spin text-muted-foreground" />
          ) : (
            <SharingAuditList events={sharingEvents} />
          )}
        </TabsContent>
      </Tabs>

      <p className="text-xs text-muted-foreground">{t("proposal_note")}</p>
    </div>
  );
}