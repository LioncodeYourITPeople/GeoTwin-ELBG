import Link from "next/link";
import { Network } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { PageHeader } from "@/components/page-header";
import { DataspaceStatusBanner } from "@/components/sharing/dataspace-status-banner";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { DataspaceStatus } from "@/lib/sharing-types";
import { buttonVariants } from "@/components/ui/button-variants";
import { cn } from "@/lib/utils";

type SharingEdcPanelProps = {
  initialDataspace: DataspaceStatus | null;
};

export async function SharingEdcPanel({ initialDataspace }: SharingEdcPanelProps) {
  const t = await getTranslations("sharing");

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("edc_page_title")}
        description={t("edc_page_desc")}
        icon={Network}
        actions={
          <Link href="/sharing" className={cn(buttonVariants({ variant: "outline", size: "sm" }))}>
            {t("edc_page_back_sharing")}
          </Link>
        }
      />

      <DataspaceStatusBanner dataspace={initialDataspace} />

      <Card>
        <CardHeader>
          <CardTitle>{t("edc_page_ops_title")}</CardTitle>
          <CardDescription>{t("edc_page_ops_desc")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4 text-sm">
          <ul className="list-inside list-disc space-y-1 text-muted-foreground">
            <li>
              <code className="text-foreground">make edc.up</code> — {t("edc_page_cmd_up")}
            </li>
            <li>
              <code className="text-foreground">make edc.bootstrap</code> — {t("edc_page_cmd_bootstrap")}
            </li>
            <li>
              <code className="text-foreground">make edc.verify</code> — {t("edc_page_cmd_verify")}
            </li>
            <li>
              <code className="text-foreground">make edc.pull-dev GRANT_ID=…</code> —{" "}
              {t("edc_page_cmd_pull")}
            </li>
          </ul>
          <p className="text-muted-foreground">{t("edc_page_grants_hint")}</p>
          <Button asChild size="sm">
            <Link href="/sharing">{t("edc_page_open_sharing")}</Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}