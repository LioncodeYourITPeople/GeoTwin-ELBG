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
import { backendJson } from "@/lib/backend";
import {
  dataModellerSandanskiUrl,
  dataModellerUrl,
  probeHttp,
} from "@/lib/sidecar-probe";
import { userIsAdmin } from "@/lib/roles";
import { getCurrentUser } from "@/lib/session";
import { cn } from "@/lib/utils";

type DataModellerPresetStatus = {
  reference_name: string;
  status: "in_sync" | "missing" | "drift" | "unreachable";
  detail?: string | null;
};

type DataModellerStatusResponse = {
  configured: boolean;
  reachable: boolean;
  presets: DataModellerPresetStatus[];
};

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

  const user = await getCurrentUser();
  const syncStatus =
    user && userIsAdmin(user.roles)
      ? await backendJson<DataModellerStatusResponse>("/api/platform/data-modeller/status").catch(
          () => null,
        )
      : null;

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

      {syncStatus ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">{t("syncTitle")}</CardTitle>
            <CardDescription>{t("syncDescription")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            <p className="text-sm text-muted-foreground">
              {syncStatus.reachable ? t("syncApiReachable") : t("syncApiUnreachable")}
            </p>
            <ul className="space-y-1 text-sm">
              {syncStatus.presets.map((preset) => (
                <li key={preset.reference_name} className="flex flex-col gap-0.5 sm:flex-row sm:gap-2">
                  <span className="font-mono text-xs">{preset.reference_name}</span>
                  <span>{t(`syncStatus_${preset.status}`)}</span>
                  {preset.detail ? (
                    <span className="text-muted-foreground">— {preset.detail}</span>
                  ) : null}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}