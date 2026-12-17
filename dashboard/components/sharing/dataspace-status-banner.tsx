"use client";

import { useTranslations } from "next-intl";
import { AlertTriangle, Network } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import type { DataspaceStatus } from "@/lib/sharing-types";

type DataspaceStatusBannerProps = {
  dataspace: DataspaceStatus | null;
};

export function DataspaceStatusBanner({ dataspace }: DataspaceStatusBannerProps) {
  const t = useTranslations("sharing");

  if (!dataspace) {
    return null;
  }

  if (dataspace.mode === "internal") {
    return (
      <Alert>
        <Network className="h-4 w-4" />
        <AlertTitle>{t("edc_banner_internal_title")}</AlertTitle>
        <AlertDescription>{t("edc_banner_internal_desc")}</AlertDescription>
      </Alert>
    );
  }

  if (dataspace.status === "misconfigured") {
    return (
      <Alert variant="destructive">
        <AlertTriangle className="h-4 w-4" />
        <AlertTitle>{t("edc_banner_misconfigured_title")}</AlertTitle>
        <AlertDescription className="space-y-1">
          <p>{dataspace.detail ?? t("edc_banner_misconfigured_desc")}</p>
          {dataspace.missing?.length ? (
            <ul className="list-inside list-disc text-xs">
              {dataspace.missing.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          ) : null}
        </AlertDescription>
      </Alert>
    );
  }

  const statusKey =
    dataspace.status === "ok"
      ? "edc_banner_edc_ok"
      : dataspace.status === "degraded"
        ? "edc_banner_edc_degraded"
        : "edc_banner_edc_status";

  return (
    <Alert>
      <Network className="h-4 w-4" />
      <AlertTitle>{t("edc_banner_edc_title")}</AlertTitle>
      <AlertDescription>
        {t(statusKey, {
          participant: dataspace.participant_id ?? "—",
          grants: dataspace.grants_active ?? 0,
        })}
      </AlertDescription>
    </Alert>
  );
}