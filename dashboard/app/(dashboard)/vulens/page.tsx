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
import { probeHttp, vulensUrl } from "@/lib/sidecar-probe";

export default async function VulensPage() {
  const baseUrl = vulensUrl();
  if (!(await probeHttp(`${baseUrl}/v2/health/ready`))) {
    notFound();
  }

  const t = await getTranslations("vulens");

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-4 p-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("title")}</CardTitle>
          <CardDescription>{t("description")}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col items-start gap-4">
          <a
            href={`${baseUrl}/v2/models/vulens/infer`}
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
