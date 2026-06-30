"use client";

import { BarChart3, Leaf, Map as MapIcon, Sparkles } from "lucide-react";
import Link from "next/link";

import { DashboardStats } from "@/components/dashboard/dashboard-stats";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import type { DashboardStats as DashboardStatsData } from "@/lib/dashboard-stats-types";
import { highlightIconClass, LINK_HIGHLIGHT } from "@/lib/theme-highlights";
import type { AuthUser } from "@/lib/session";

type DashboardShellProps = {
  user: AuthUser;
  stats: DashboardStatsData;
};

const serviceCards = [
  {
    title: "Environmental risk forecast",
    description:
      "48–72 hour air quality and health risk predictions powered by LSTM models.",
    icon: Sparkles,
    href: "/ml",
    cta: "Open ML jobs",
  },
  {
    title: "Policy scenario explorer",
    description:
      "Run what-if scenarios and compare projected outcomes before decisions.",
    icon: MapIcon,
    href: "/scenarios",
    cta: "Open scenario explorer",
  },
  {
    title: "Sensitivity analysis",
    description:
      "Rank policy levers by impact and see how strongly each parameter affects PM2.5.",
    icon: BarChart3,
    href: "/scenarios/sensitivity",
    cta: "Open sensitivity analysis",
  },
  {
    title: "Community indicators",
    description:
      "Monitor sensors, satellite feeds, and official EU environmental datasets.",
    icon: Leaf,
    href: "/map",
    cta: "Open layers map",
  },
];

export function DashboardShell({ user, stats }: DashboardShellProps) {
  const displayName =
    user.name ?? user.username ?? user.email ?? "GeoTwin user";

  return (
    <>
      <section className="space-y-2">
        <h1 className="page-title-accent text-3xl font-semibold tracking-tight">
          Welcome back, {displayName.split(" ")[0]}
        </h1>
        <p className="max-w-2xl text-muted-foreground">
          Your dashboard for environmental monitoring, predictive alerts, and
          policy scenario analysis across pilot municipalities.
        </p>
      </section>

      <Separator className="my-8" />

      <DashboardStats groups={stats.groups} />

      <Separator className="my-8" />

      <section className="grid gap-4 sm:grid-cols-2">
        {serviceCards.map((service, index) => (
          <Card key={service.title} className="border-border/70">
            <CardHeader>
              <div
                className={cn(
                  "mb-2 flex size-10 items-center justify-center rounded-lg",
                  highlightIconClass(index),
                )}
              >
                <service.icon className="size-5" />
              </div>
              <CardTitle>{service.title}</CardTitle>
              <CardDescription>{service.description}</CardDescription>
            </CardHeader>
            <CardContent>
              <Link href={service.href} className={cn("text-sm", LINK_HIGHLIGHT)}>
                {service.cta}
              </Link>
            </CardContent>
          </Card>
        ))}
      </section>
    </>
  );
}
