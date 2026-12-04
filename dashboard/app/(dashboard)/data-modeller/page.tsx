import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { buttonVariants } from "@/components/ui/button-variants";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { dataModellerUrl, probeHttp } from "@/lib/sidecar-probe";

export default async function DataModellerPage() {
  const modellerUrl = dataModellerUrl();
  if (!(await probeHttp(modellerUrl))) {
    notFound();
  }

  const t = await getTranslations("dataModeller");

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-4 p-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("title")}</CardTitle>
          <CardDescription>{t("description")}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col items-start gap-4">
          <a
            href={modellerUrl}
            target="_blank"
            rel="noreferrer"
            className={buttonVariants()}
          >
            {t("open")}
          </a>
          <p className="text-sm text-muted-foreground">{t("note")}</p>
        </CardContent>
      </Card>
    </div>
  );
}
