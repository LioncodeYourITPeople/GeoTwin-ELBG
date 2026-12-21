import { notFound, redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { StewardPanel } from "@/components/data-modeller/steward-panel";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { backendJson } from "@/lib/backend";
import type { DataModellerCatalogResponse } from "@/lib/data-modeller";
import {
  dataModellerSandanskiUrl,
  dataModellerUrl,
  probeHttp,
} from "@/lib/sidecar-probe";
import { getCurrentUser } from "@/lib/session";

const emptyCatalog: DataModellerCatalogResponse = {
  configured: false,
  reachable: false,
  items: [],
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
  if (!user) {
    redirect("/login");
  }

  const catalog = await backendJson<DataModellerCatalogResponse>(
    "/api/platform/data-modeller/catalog",
  ).catch(() => emptyCatalog);

  const t = await getTranslations("dataModeller");

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-4 p-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("title")}</CardTitle>
          <CardDescription>{t("description")}</CardDescription>
        </CardHeader>
      </Card>

      <StewardPanel
        initialCatalog={catalog}
        userRoles={user.roles}
        nestosUrl={nestosUp ? nestosUrl : null}
        sandanskiUrl={sandanskiUp ? sandanskiUrl : null}
      />
    </div>
  );
}