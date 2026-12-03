import { getTranslations } from "next-intl/server";

import { buttonVariants } from "@/components/ui/button-variants";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

const DATA_MODELLER_URL =
  process.env.NEXT_PUBLIC_DATA_MODELLER_URL ?? "http://localhost:5001";

export default async function DataModellerPage() {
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
            href={DATA_MODELLER_URL}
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
