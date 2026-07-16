"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import { Download, LoaderCircle, RefreshCw, ShieldCheck, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";

import { PageHeader } from "@/components/page-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { LINK_HIGHLIGHT } from "@/lib/theme-highlights";
import { municipalityLabel } from "@/lib/pilots";
import { getDashboardProfile } from "@/lib/roles";
import type { AuthUser } from "@/lib/session";
import {
  summarizeExport,
  type DataDeletionResponse,
  type DataExportResponse,
} from "@/lib/my-data-types";

type MyDataPanelProps = {
  user: AuthUser;
  initialExport: DataExportResponse | null;
};

export function MyDataPanel({ user, initialExport }: MyDataPanelProps) {
  const t = useTranslations("my_data");
  const [exportData, setExportData] = useState(initialExport);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deleteResult, setDeleteResult] = useState<DataDeletionResponse | null>(null);

  const sections = useMemo(
    () => (exportData ? summarizeExport(exportData) : []),
    [exportData],
  );

  const totalRecords = useMemo(
    () => sections.reduce((sum, section) => sum + section.count, 0),
    [sections],
  );

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch("/api/backend/api/me/data", { cache: "no-store" });
      if (!response.ok) {
        throw new Error(await response.text());
      }
      setExportData((await response.json()) as DataExportResponse);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("load_failed"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  const downloadJson = useCallback(async () => {
    setError(null);
    try {
      const response = await fetch("/api/backend/api/me/export", { cache: "no-store" });
      if (!response.ok) {
        throw new Error(await response.text());
      }
      const payload = await response.json();
      const blob = new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `geotwin-my-data-${user.sub}.json`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("download_failed"));
    }
  }, [t, user.sub]);

  const deleteMyData = useCallback(async () => {
    if (!window.confirm(t("delete_confirm"))) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const response = await fetch("/api/backend/api/me", {
        method: "DELETE",
        cache: "no-store",
      });
      if (!response.ok) {
        throw new Error(await response.text());
      }
      setDeleteResult((await response.json()) as DataDeletionResponse);
      setExportData(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("delete_failed"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  return (
    <div className="space-y-6">
      <PageHeader
        icon={ShieldCheck}
        title={t("page_title")}
        description={t("page_desc")}
        actions={
          <>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void refresh()}
              disabled={loading}
            >
              {loading ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <RefreshCw className="size-4" />
              )}
              {t("refresh")}
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => void downloadJson()}
              disabled={loading}
            >
              <Download className="size-4" />
              {t("download_json")}
            </Button>
          </>
        }
      />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{t("error_title")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {deleteResult ? (
        <Alert>
          <AlertTitle>{t("delete_success_title")}</AlertTitle>
          <AlertDescription>{deleteResult.message}</AlertDescription>
        </Alert>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>{t("profile_title")}</CardTitle>
          <CardDescription>{t("profile_desc")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          <p>
            <span className="font-medium">{t("field_name")}:</span>{" "}
            {user.name ?? "—"}
          </p>
          <p>
            <span className="font-medium">{t("field_email")}:</span>{" "}
            {user.email ?? "—"}
          </p>
          <p>
            <span className="font-medium">{t("field_username")}:</span>{" "}
            {user.username ?? "—"}
          </p>
          <p>
            <span className="font-medium">{t("field_roles")}:</span>{" "}
            {user.roles.length > 0 ? user.roles.join(", ") : "—"}
          </p>
          <p>
            <span className="font-medium">{t("field_account_type")}:</span>{" "}
            {t(
              getDashboardProfile(user.roles) === "admin"
                ? "account_admin"
                : getDashboardProfile(user.roles) === "municipal"
                  ? "account_municipal"
                  : "account_research",
            )}
          </p>
          <p>
            <span className="font-medium">{t("field_pilot")}:</span>{" "}
            {getDashboardProfile(user.roles) === "admin"
              ? t("pilot_all")
              : municipalityLabel(user.pilotCase ?? user.realm)}
          </p>
          <p className="text-xs text-muted-foreground">{t("keycloak_note")}</p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("your_data")}</CardTitle>
          <CardDescription>{t("your_data_desc")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {exportData ? (
            <>
              <p className="text-sm text-muted-foreground">
                {t("exported_at", {
                  time: new Date(exportData.exported_at).toLocaleString(),
                })}
              </p>
              <p className="text-sm">
                {t("total_records", { count: totalRecords })}
              </p>
              <ul className="grid gap-2 sm:grid-cols-2">
                {sections.map((section) => (
                  <li
                    key={section.key}
                    className="flex items-center justify-between rounded-lg border border-border/70 px-3 py-2 text-sm"
                  >
                    <span>{t(`section_${section.key}`)}</span>
                    <span className="font-mono font-medium">{section.count}</span>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p className="text-sm text-muted-foreground">{t("no_data")}</p>
          )}
          <p className="text-xs text-muted-foreground">
            {t("privacy_guide")}{" "}
            <Link href="/help/data-and-privacy" className={LINK_HIGHLIGHT}>
              {t("privacy_guide_link")}
            </Link>
          </p>
        </CardContent>
      </Card>

      <Card className="border-destructive/30">
        <CardHeader>
          <CardTitle>{t("delete_title")}</CardTitle>
          <CardDescription>{t("delete_desc")}</CardDescription>
        </CardHeader>
        <CardContent>
          <Button
            type="button"
            variant="destructive"
            onClick={() => void deleteMyData()}
            disabled={loading || deleteResult !== null}
          >
            <Trash2 className="size-4" />
            {t("delete_button")}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
