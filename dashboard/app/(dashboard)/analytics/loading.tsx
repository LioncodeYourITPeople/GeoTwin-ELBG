import { BarChart3, LoaderCircle } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { PageHeader } from "@/components/page-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

export default async function AnalyticsLoading() {
  const t = await getTranslations("analytics");

  return (
    <div className="space-y-8">
      <PageHeader
        icon={BarChart3}
        title={t("loading_title")}
        description={t("loading_desc")}
      />
      <Alert>
        <LoaderCircle className="size-4 animate-spin" />
        <AlertTitle>{t("loading_title")}</AlertTitle>
        <AlertDescription>{t("loading_desc")}</AlertDescription>
      </Alert>
    </div>
  );
}
