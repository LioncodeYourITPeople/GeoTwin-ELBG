"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Database, HardDrive, LoaderCircle, Play, RefreshCw, RotateCcw } from "lucide-react";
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
  enqueueBackupRestore,
  enqueueBackupRun,
  fetchBackups,
  restoreServiceForKind,
  RESTORE_PHRASES,
  type BackupFileItem,
  type BackupKind,
  type BackupTarget,
} from "@/lib/backups";
import { cn } from "@/lib/utils";

import { JobMonitor } from "./job-monitor";

function formatBytes(size: number): string {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KiB`;
  if (size < 1024 * 1024 * 1024) return `${(size / (1024 * 1024)).toFixed(1)} MiB`;
  return `${(size / (1024 * 1024 * 1024)).toFixed(2)} GiB`;
}

const BACKUP_KINDS: BackupKind[] = ["geotwin", "scorpio", "garage"];

export function BackupRestoreTool() {
  const t = useTranslations("tools");
  const tc = useTranslations("common");
  const [items, setItems] = useState<BackupFileItem[]>([]);
  const [rootDisplay, setRootDisplay] = useState(".geotwin/backups/");
  const [loading, setLoading] = useState(true);
  const [runningTarget, setRunningTarget] = useState<BackupTarget | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [phrase, setPhrase] = useState("");
  const [restoring, setRestoring] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [monitorJobId, setMonitorJobId] = useState<number | null>(null);

  const selected = useMemo(
    () => items.find((item) => item.id === selectedId) ?? null,
    [items, selectedId],
  );

  const expectedPhrase = selected
    ? RESTORE_PHRASES[restoreServiceForKind(selected.kind)]
    : "";

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const inventory = await fetchBackups();
      setItems(inventory.items);
      setRootDisplay(inventory.backups_root_display);
    } catch (err) {
      setItems([]);
      setError(err instanceof Error ? err.message : t("backup_load_error"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  const runBackup = useCallback(
    async (target: BackupTarget) => {
      if (target === "all" && !window.confirm(t("backup_run_all_confirm"))) {
        return;
      }
      setRunningTarget(target);
      setError(null);
      setSuccess(null);
      try {
        const result = await enqueueBackupRun(target);
        setMonitorJobId(result.job_id);
        setSuccess(t("backup_queued", { jobId: result.job_id }));
      } catch (err) {
        setError(err instanceof Error ? err.message : t("backup_run_error"));
      } finally {
        setRunningTarget(null);
      }
    },
    [t],
  );

  const handleRestore = useCallback(async () => {
    if (!selected) return;
    if (!window.confirm(t("backup_restore_confirm"))) {
      return;
    }
    const service = restoreServiceForKind(selected.kind);
    setRestoring(true);
    setError(null);
    setSuccess(null);
    try {
      const result = await enqueueBackupRestore(selected.id, service, phrase);
      setMonitorJobId(result.job_id);
      setSuccess(t("backup_restore_queued", { jobId: result.job_id }));
      setPhrase("");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("backup_restore_error"));
    } finally {
      setRestoring(false);
    }
  }, [phrase, selected, t]);

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <HardDrive className="size-5 text-primary" aria-hidden />
            {t("backup_title")}
          </CardTitle>
          <CardDescription>{t("backup_description")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            {t("backup_root_label")}: <code className="text-xs">{rootDisplay}</code>
          </p>
          <div className="flex flex-wrap gap-2">
            {BACKUP_KINDS.map((kind) => (
              <Button
                key={kind}
                type="button"
                variant="outline"
                disabled={runningTarget !== null}
                onClick={() => void runBackup(kind)}
              >
                {runningTarget === kind ? (
                  <LoaderCircle className="size-4 animate-spin" aria-hidden />
                ) : (
                  <Play className="size-4" aria-hidden />
                )}
                {t(`backup_run_${kind}`)}
              </Button>
            ))}
            <Button
              type="button"
              variant="secondary"
              disabled={runningTarget !== null}
              onClick={() => void runBackup("all")}
            >
              {runningTarget === "all" ? (
                <LoaderCircle className="size-4 animate-spin" aria-hidden />
              ) : (
                <Play className="size-4" aria-hidden />
              )}
              {t("backup_run_all")}
            </Button>
            <Button type="button" variant="ghost" disabled={loading} onClick={() => void load()}>
              {loading ? (
                <LoaderCircle className="size-4 animate-spin" aria-hidden />
              ) : (
                <RefreshCw className="size-4" aria-hidden />
              )}
              {tc("refresh")}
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
                {monitorJobId ? (
                  <Link
                    href={`/jobs?job=${monitorJobId}`}
                    className={cn(buttonVariants({ variant: "link", size: "sm" }), "h-auto p-0")}
                  >
                    {t("backup_open_job")}
                  </Link>
                ) : null}
              </AlertDescription>
            </Alert>
          ) : null}

          {monitorJobId ? <JobMonitor jobId={monitorJobId} onDone={() => void load()} /> : null}

          <div className="overflow-x-auto rounded-md border">
            <table className="w-full min-w-[32rem] text-sm">
              <thead className="bg-muted/50 text-left">
                <tr>
                  <th className="px-3 py-2">{t("backup_col_file")}</th>
                  <th className="px-3 py-2">{t("backup_col_kind")}</th>
                  <th className="px-3 py-2">{t("backup_col_size")}</th>
                  <th className="px-3 py-2">{t("backup_col_modified")}</th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr>
                    <td colSpan={4} className="px-3 py-6 text-center text-muted-foreground">
                      {tc("loading")}
                    </td>
                  </tr>
                ) : items.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-3 py-6 text-center text-muted-foreground">
                      {t("backup_empty")}
                    </td>
                  </tr>
                ) : (
                  items.map((item) => (
                    <tr
                      key={item.id}
                      className={cn(
                        "border-t cursor-pointer hover:bg-muted/30",
                        selectedId === item.id && "bg-primary/5",
                      )}
                      onClick={() => setSelectedId(item.id)}
                    >
                      <td className="px-3 py-2 font-mono text-xs">{item.id}</td>
                      <td className="px-3 py-2">{t(`backup_kind_${item.kind}`)}</td>
                      <td className="px-3 py-2">{formatBytes(item.size_bytes)}</td>
                      <td className="px-3 py-2 text-muted-foreground">
                        {new Date(item.modified_at).toLocaleString()}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <Card className="border-destructive/40">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg text-destructive">
            <RotateCcw className="size-5" aria-hidden />
            {t("backup_restore_title")}
          </CardTitle>
          <CardDescription>{t("backup_restore_description")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {selected ? (
            <p className="text-sm">
              <Database className="mr-1 inline size-4" aria-hidden />
              {t("backup_restore_selected", { id: selected.id })}
            </p>
          ) : (
            <p className="text-sm text-muted-foreground">{t("backup_restore_select_hint")}</p>
          )}

          <div className="space-y-2">
            <Label htmlFor="restore-phrase">{t("backup_phrase_label")}</Label>
            <Input
              id="restore-phrase"
              value={phrase}
              onChange={(e) => setPhrase(e.target.value)}
              disabled={!selected}
              placeholder={expectedPhrase}
              autoComplete="off"
            />
            {selected ? (
              <p className="text-xs text-muted-foreground">
                {t("backup_phrase_hint", { phrase: expectedPhrase })}
              </p>
            ) : null}
          </div>

          <Button
            type="button"
            variant="destructive"
            disabled={
              !selected || restoring || phrase.trim() !== expectedPhrase || !expectedPhrase
            }
            onClick={() => void handleRestore()}
          >
            {restoring ? (
              <LoaderCircle className="size-4 animate-spin" aria-hidden />
            ) : (
              <RotateCcw className="size-4" aria-hidden />
            )}
            {t("backup_restore_submit")}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}