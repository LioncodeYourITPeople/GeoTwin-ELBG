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
import { participateUrl, probeHttp } from "@/lib/sidecar-probe";
import { cn } from "@/lib/utils";

export default async function ParticipatePage() {
  const baseUrl = participateUrl();
  if (!(await probeHttp(baseUrl))) {
    notFound();
  }

  const t = await getTranslations("participate");

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-4 p-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("title")}</CardTitle>
          <CardDescription>{t("description")}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col items-start gap-3">
          <a
            href={`${baseUrl}/users/auth/nestos`}
            className={buttonVariants()}
          >
            {t("signInNestos")}
          </a>
          <a
            href={`${baseUrl}/users/auth/sandanski`}
            className={cn(buttonVariants({ variant: "outline" }))}
          >
            {t("signInSandanski")}
          </a>
        </CardContent>
      </Card>
    </div>
  );
}
