"use client";

import { useTranslations } from "next-intl";
import type { ComponentType } from "react";
import Link from "next/link";
import {
  BarChart3,
  Brain,
  Database,
  Layers,
  Network,
  Shapes,
} from "lucide-react";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { DashboardStatGroup } from "@/lib/dashboard-stats-types";
import { highlightIconClass } from "@/lib/theme-highlights";
import { cn } from "@/lib/utils";

type DashboardStatsProps = {
  groups: DashboardStatGroup[];
};

const groupIcons: Record<string, ComponentType<{ className?: string }>> = {
  datasets: Database,
  entities: Network,
  layers: Layers,
  "data-models": Shapes,
  ml: Brain,
  ingestion: BarChart3,
};

function formatValue(value: number | string): string {
  if (typeof value === "number") {
    return value.toLocaleString();
  }
  return value;
}

function StatGroupCard({
  group,
  index,
}: {
  group: DashboardStatGroup;
  index: number;
}) {
  const Icon = groupIcons[group.id] ?? BarChart3;
  const title = group.href ? (
    <Link
      href={group.href}
      className="underline-offset-4 hover:underline"
    >
      {group.title}
    </Link>
  ) : (
    group.title
  );

  return (
    <Card className="border-border/70">
      <CardHeader className="pb-3">
        <div className="flex items-start gap-3">
          <div
            className={cn(
              "flex size-9 shrink-0 items-center justify-center rounded-lg",
              highlightIconClass(index),
            )}
          >
            <Icon className="size-4" />
          </div>
          <div className="min-w-0 space-y-1">
            <CardTitle className="text-base">{title}</CardTitle>
            {group.description ? (
              <CardDescription>{group.description}</CardDescription>
            ) : null}
          </div>
        </div>
      </CardHeader>
      <CardContent className="pt-0">
        <dl className="divide-y divide-border/70">
          {group.rows.map((row) => (
            <div
              key={row.id}
              className={cn(
                "flex items-start justify-between gap-4 py-2.5 text-sm first:pt-0 last:pb-0",
                row.id.endsWith("-total") && "font-medium",
              )}
            >
              <dt className="min-w-0 text-muted-foreground">
                {row.href ? (
                  <Link
                    href={row.href}
                    className="text-foreground underline-offset-4 hover:underline"
                  >
                    {row.label}
                  </Link>
                ) : (
                  row.label
                )}
              </dt>
              <dd className="shrink-0 text-right tabular-nums">{formatValue(row.value)}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}

export function DashboardStats({ groups }: DashboardStatsProps) {
  const t = useTranslations("dashboard");
  if (groups.length === 0) {
    return (
      <section className="rounded-lg border border-dashed border-border/80 bg-muted/20 px-4 py-8 text-center text-sm text-muted-foreground">
        {t("stats_unavailable")}
      </section>
    );
  }

  return (
    <section className="space-y-4">
      <div className="space-y-1">
        <h2 className="text-xl font-semibold tracking-tight">{t("platform_overview")}</h2>
        <p className="text-sm text-muted-foreground">{t("stats_description")}</p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {groups.map((group, index) => (
          <StatGroupCard key={group.id} group={group} index={index} />
        ))}
      </div>
    </section>
  );
}
