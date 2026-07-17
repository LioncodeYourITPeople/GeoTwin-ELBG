"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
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
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { LINK_HIGHLIGHT } from "@/lib/theme-highlights";
import { municipalityLabel } from "@/lib/pilots";
import { getDashboardProfile } from "@/lib/roles";
import type { AuthUser } from "@/lib/session";
import {
  summarizeExport,
  type DataDeletionResponse,
  type DataExportResponse,
} from "@/lib/my-data-types";

type ProfileData = {
  id: string;
  username: string;
  email: string;
  firstName: string;
  lastName: string;
  enabled: boolean;
  pilotCase: string | null;
  roles: string[];
};

type MyDataPanelProps = {
  user: AuthUser;
  initialExport: DataExportResponse | null;
  initialProfile: ProfileData | null;
};

async function readError(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { error?: string };
    if (payload.error) {
      return payload.error;
    }
  } catch {
    /* ignore */
  }
  return response.statusText || "Request failed";
}

export function MyDataPanel({
  user,
  initialExport,
  initialProfile,
}: MyDataPanelProps) {
  const t = useTranslations("my_data");
  const tc = useTranslations("common");
  const router = useRouter();
  const [exportData, setExportData] = useState(initialExport);
  const [profile, setProfile] = useState<ProfileData | null>(initialProfile);
  const [loading, setLoading] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPassword, setSavingPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [deleteResult, setDeleteResult] = useState<DataDeletionResponse | null>(null);

  const [email, setEmail] = useState(initialProfile?.email ?? user.email ?? "");
  const [firstName, setFirstName] = useState(initialProfile?.firstName ?? "");
  const [lastName, setLastName] = useState(initialProfile?.lastName ?? "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const sections = useMemo(
    () => (exportData ? summarizeExport(exportData) : []),
    [exportData],
  );

  const totalRecords = useMemo(
    () => sections.reduce((sum, section) => sum + section.count, 0),
    [sections],
  );

  const accountTypeKey =
    getDashboardProfile(user.roles) === "admin"
      ? "account_admin"
      : getDashboardProfile(user.roles) === "municipal"
        ? "account_municipal"
        : "account_research";

  useEffect(() => {
    if (initialProfile) {
      return;
    }
    let cancelled = false;
    void (async () => {
      try {
        const response = await fetch("/api/me/profile", { cache: "no-store" });
        if (!response.ok) {
          return;
        }
        const payload = (await response.json()) as { profile: ProfileData };
        if (cancelled) {
          return;
        }
        setProfile(payload.profile);
        setEmail(payload.profile.email);
        setFirstName(payload.profile.firstName);
        setLastName(payload.profile.lastName);
      } catch {
        /* keep session-based fallback */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [initialProfile]);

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

  async function saveProfile(event: FormEvent) {
    event.preventDefault();
    setSavingProfile(true);
    setError(null);
    setSuccess(null);
    try {
      const response = await fetch("/api/me/profile", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, firstName, lastName }),
      });
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      const payload = (await response.json()) as { profile: ProfileData };
      setProfile(payload.profile);
      setEmail(payload.profile.email);
      setFirstName(payload.profile.firstName);
      setLastName(payload.profile.lastName);
      setSuccess(t("profile_saved"));
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("profile_save_failed"));
    } finally {
      setSavingProfile(false);
    }
  }

  async function changePassword(event: FormEvent) {
    event.preventDefault();
    if (newPassword !== confirmPassword) {
      setError(t("passwords_mismatch"));
      return;
    }
    setSavingPassword(true);
    setError(null);
    setSuccess(null);
    try {
      const response = await fetch("/api/me/password", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ currentPassword, newPassword }),
      });
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setSuccess(t("password_saved"));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("password_save_failed"));
    } finally {
      setSavingPassword(false);
    }
  }

  const displayUsername =
    profile?.username || user.username || user.email || "—";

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

      {success ? (
        <Alert>
          <AlertTitle>{tc("success")}</AlertTitle>
          <AlertDescription>{success}</AlertDescription>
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
        <CardContent>
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => void saveProfile(e)}>
            <FormField id="profile-username" label={t("field_username")}>
              {(fieldProps) => (
                <Input {...fieldProps} value={displayUsername} disabled />
              )}
            </FormField>
            <FormField id="profile-email" label={t("field_email")} required>
              {(fieldProps) => (
                <Input
                  {...fieldProps}
                  type="email"
                  required
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                />
              )}
            </FormField>
            <FormField id="profile-first" label={t("field_first_name")}>
              {(fieldProps) => (
                <Input
                  {...fieldProps}
                  value={firstName}
                  onChange={(event) => setFirstName(event.target.value)}
                />
              )}
            </FormField>
            <FormField id="profile-last" label={t("field_last_name")}>
              {(fieldProps) => (
                <Input
                  {...fieldProps}
                  value={lastName}
                  onChange={(event) => setLastName(event.target.value)}
                />
              )}
            </FormField>
            <div className="space-y-2 text-sm sm:col-span-2">
              <p>
                <span className="font-medium">{t("field_account_type")}:</span>{" "}
                {t(accountTypeKey)}
              </p>
              <p>
                <span className="font-medium">{t("field_roles")}:</span>{" "}
                {(profile?.roles ?? user.roles).length > 0
                  ? (profile?.roles ?? user.roles).join(", ")
                  : "—"}
              </p>
              <p>
                <span className="font-medium">{t("field_pilot")}:</span>{" "}
                {getDashboardProfile(user.roles) === "admin"
                  ? t("pilot_all")
                  : municipalityLabel(
                      profile?.pilotCase ?? user.pilotCase ?? user.realm,
                    )}
              </p>
            </div>
            <div className="sm:col-span-2">
              <Button type="submit" disabled={savingProfile}>
                {savingProfile ? (
                  <LoaderCircle className="size-4 animate-spin" />
                ) : null}
                {t("save_profile")}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("password_title")}</CardTitle>
          <CardDescription>{t("password_desc")}</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="grid max-w-md gap-4" onSubmit={(e) => void changePassword(e)}>
            <FormField id="current-password" label={t("field_current_password")} required>
              {(fieldProps) => (
                <Input
                  {...fieldProps}
                  type="password"
                  autoComplete="current-password"
                  required
                  value={currentPassword}
                  onChange={(event) => setCurrentPassword(event.target.value)}
                />
              )}
            </FormField>
            <FormField id="new-password" label={t("field_new_password")} required>
              {(fieldProps) => (
                <Input
                  {...fieldProps}
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={8}
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                />
              )}
            </FormField>
            <FormField id="confirm-password" label={t("field_confirm_password")} required>
              {(fieldProps) => (
                <Input
                  {...fieldProps}
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={8}
                  value={confirmPassword}
                  onChange={(event) => setConfirmPassword(event.target.value)}
                />
              )}
            </FormField>
            <Button type="submit" disabled={savingPassword}>
              {savingPassword ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : null}
              {t("change_password")}
            </Button>
          </form>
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
