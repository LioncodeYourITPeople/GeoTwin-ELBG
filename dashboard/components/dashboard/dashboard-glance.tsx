"use client";

import { useTranslations } from "next-intl";

import { Card, CardContent } from "@/components/ui/card";
import type { DashboardStatGroup } from "@/lib/dashboard-stats-types";
import { cn } from "@/lib/utils";

function rowValue(
  groups: DashboardStatGroup[],
  groupId: string,
  rowId: string,
): string | number | null {
  const group = groups.find((g) => g.id === groupId);
  const row = group?.rows.find((r) => r.id === rowId);
  return row?.value ?? null;
}

type DashboardGlanceProps = {
  groups: DashboardStatGroup[];
};

export function DashboardGlance({ groups }: DashboardGlanceProps) {
  const t = useTranslations("dashboard");

  if (groups.length === 0) {
    return null;
  }

  const datasets = rowValue(groups, "datasets", "datasets-total");
  const layers = rowValue(groups, "layers", "layers-total");
  const mlDataset = rowValue(groups, "ml", "ml-dataset");
  const mlLstm = rowValue(groups, "ml", "ml-lstm");

  const tiles = [
    {
      id: "datasets",
      label: t("glance_datasets"),
      value: datasets ?? "—",
      hint: t("glance_datasets_hint"),
    },
    {
      id: "layers",
      label: t("glance_layers"),
      value: layers ?? "—",
      hint: t("glance_layers_hint"),
    },
    {
      id: "ml",
      label: t("glance_ml"),
      value:
        mlDataset && mlLstm
          ? `${mlDataset} · ${mlLstm}`
          : (mlDataset ?? mlLstm ?? "—"),
      hint: t("glance_ml_hint"),
    },
  ];

  return (
    <section className="space-y-3">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
        {t("glance_title")}
      </h2>
      <div className="grid gap-3 sm:grid-cols-3">
        {tiles.map((tile, index) => (
          <Card
            key={tile.id}
            className={cn(
              "border-border/70 bg-card/80",
              index === 0 && "sm:bg-gradient-to-br sm:from-primary/[0.04] sm:to-card",
            )}
          >
            <CardContent className="space-y-1 p-4">
              <p className="text-xs font-medium text-muted-foreground">{tile.label}</p>
              <p className="text-2xl font-semibold tabular-nums tracking-tight">
                {String(tile.value)}
              </p>
              <p className="text-[11px] leading-snug text-muted-foreground">{tile.hint}</p>
            </CardContent>
          </Card>
        ))}
      </div>
    </section>
  );
}