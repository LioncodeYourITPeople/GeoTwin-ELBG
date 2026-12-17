"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { Copy, KeyRound, LoaderCircle } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { DataspaceStatus, GrantTransferCredentials, ShareGrant } from "@/lib/sharing-types";
import { edcBridgeActive, isConsumerGrant } from "@/lib/sharing-types";
import type { PilotRealm } from "@/lib/pilots";
import { normalizePilotRealm } from "@/lib/pilots";
import { userIsAdmin } from "@/lib/roles";
import type { AuthUser } from "@/lib/session";

type GrantEdcPanelProps = {
  grant: ShareGrant;
  user: AuthUser;
  homePilot: PilotRealm;
  dataspace: DataspaceStatus | null;
};

async function copyText(value: string): Promise<void> {
  await navigator.clipboard.writeText(value);
}

export function GrantEdcPanel({
  grant,
  user,
  homePilot,
  dataspace,
}: GrantEdcPanelProps) {
  const t = useTranslations("sharing");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [credentials, setCredentials] = useState<GrantTransferCredentials | null>(null);
  const [copied, setCopied] = useState<"url" | "token" | null>(null);

  const showEdc =
    dataspace?.mode === "edc" ||
    Boolean(grant.edc_agreement_id || grant.edc_asset_id);
  if (!showEdc) {
    return null;
  }

  const canFetchCredentials =
    edcBridgeActive(dataspace) &&
    (isConsumerGrant(grant, homePilot) ||
      userIsAdmin(user.roles) ||
      grant.granted_to_sub === user.sub);

  async function loadCredentials() {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(
        `/api/backend/api/sharing/grants/${encodeURIComponent(grant.grant_id)}/transfer-credentials`,
        { cache: "no-store" },
      );
      if (!response.ok) {
        const body = await response.text();
        throw new Error(body || response.statusText);
      }
      const payload = (await response.json()) as GrantTransferCredentials;
      setCredentials(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("edc_credentials_failed"));
    } finally {
      setLoading(false);
    }
  }

  async function handleCopy(kind: "url" | "token", value: string) {
    await copyText(value);
    setCopied(kind);
    window.setTimeout(() => setCopied(null), 2000);
  }

  return (
    <div className="mt-3 space-y-2 border-t pt-3 text-xs">
      <p className="font-medium text-muted-foreground">{t("edc_grant_section")}</p>
      {grant.edc_agreement_id ? (
        <p className="font-mono break-all">
          <span className="text-muted-foreground">{t("edc_agreement_id")}: </span>
          {grant.edc_agreement_id}
        </p>
      ) : (
        <p className="text-muted-foreground">{t("edc_agreement_pending")}</p>
      )}
      {grant.edc_asset_id ? (
        <p className="font-mono break-all">
          <span className="text-muted-foreground">{t("edc_asset_id")}: </span>
          {grant.edc_asset_id}
        </p>
      ) : null}
      {canFetchCredentials ? (
        <div className="space-y-2 pt-1">
          {!credentials ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={loading}
              onClick={() => void loadCredentials()}
            >
              {loading ? (
                <LoaderCircle className="mr-2 h-3.5 w-3.5 animate-spin" />
              ) : (
                <KeyRound className="mr-2 h-3.5 w-3.5" />
              )}
              {t("edc_get_credentials")}
            </Button>
          ) : null}
          {error ? <p className="text-destructive">{error}</p> : null}
          {credentials ? (
            <div className="space-y-2 rounded-md bg-muted/50 p-2">
              <p className="text-muted-foreground">{t("edc_credentials_hint")}</p>
              <p className="break-all font-mono">{credentials.distribution_url}</p>
              <CopyAction
                label={t("edc_copy_url")}
                copied={copied === "url"}
                copiedLabel={t("edc_copied")}
                onCopy={() => void handleCopy("url", credentials.distribution_url)}
              />
              <p className="break-all font-mono [overflow-wrap:anywhere]">
                {credentials.transfer_token.slice(0, 24)}…
              </p>
              <CopyAction
                label={t("edc_copy_token")}
                copied={copied === "token"}
                copiedLabel={t("edc_copied")}
                onCopy={() => void handleCopy("token", credentials.transfer_token)}
              />
            </div>
          ) : null}
        </div>
      ) : null}
      {normalizePilotRealm(grant.provider_pilot) === homePilot && !grant.edc_agreement_id && edcBridgeActive(dataspace) ? (
        <p className="text-muted-foreground">{t("edc_provider_sync_hint")}</p>
      ) : null}
    </div>
  );
}

function CopyAction({
  label,
  copied,
  copiedLabel,
  onCopy,
}: {
  label: string;
  copied: boolean;
  copiedLabel: string;
  onCopy: () => void;
}) {
  return (
    <Button type="button" variant="ghost" size="sm" className="h-7 px-2" onClick={onCopy}>
      <Copy className="mr-1.5 h-3.5 w-3.5" />
      {copied ? copiedLabel : label}
    </Button>
  );
}