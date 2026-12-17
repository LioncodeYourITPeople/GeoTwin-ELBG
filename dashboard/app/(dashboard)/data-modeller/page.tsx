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
import {
  dataModellerSandanskiUrl,
  dataModellerUrl,
  probeHttp,
} from "@/lib/sidecar-probe";
import { cn } from "@/lib/utils";

export default async function DataModellerPage() {
  const nestosUrl = dataModellerUrl();
  const sandanskiUrl = dataModellerSandanskiUrl();
  const [nestosUp, sandanskiUp] = await Promise.all([
    probeHttp(nestosUrl),
    probeHttp(sandanskiUrl),
  ]);

  if (!nestosUp && !sandanskiUp) {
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
        <CardContent className="flex flex-col items-start gap-3">
          {nestosUp ? (
            <a href={nestosUrl} target="_blank" rel="noreferrer" className={buttonVariants()}>
              {t("signInNestos")}
            </a>
          ) : null}
          {sandanskiUp ? (
            <a
              href={sandanskiUrl}
              target="_blank"
              rel="noreferrer"
              className={cn(buttonVariants({ variant: nestosUp ? "outline" : "default" }))}
            >
              {t("signInSandanski")}
            </a>
          ) : null}
          <p className="text-sm text-muted-foreground">{t("note")}</p>
        </CardContent>
      </Card>
    </div>
  );
}