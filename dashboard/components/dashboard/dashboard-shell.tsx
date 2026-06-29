"use client";

import { Leaf, Map as MapIcon, Sparkles } from "lucide-react";
import Link from "next/link";

import { DashboardHeader } from "@/components/dashboard/dashboard-header";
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
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <DashboardHeader user={user} activePath="/" />

      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-8 px-4 py-8 sm:px-6">
        <section className="space-y-2">
          <h1 className="page-title-accent text-3xl font-semibold tracking-tight">
            Welcome back, {displayName.split(" ")[0]}
          </h1>
          <p className="max-w-2xl text-muted-foreground">
            Your dashboard for environmental monitoring, predictive alerts, and
            policy scenario analysis across pilot municipalities.
          </p>
        </section>

        <Separator />

        <DashboardStats groups={stats.groups} />

        <Separator />

        <section className="grid gap-4 md:grid-cols-3">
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
                {service.href ? (
                  <Link
                    href={service.href}
                    className={cn("text-sm", LINK_HIGHLIGHT)}
                  >
                    {service.cta}
                  </Link>
                ) : (
                  <p className="text-sm text-muted-foreground">{service.cta}</p>
                )}
              </CardContent>
            </Card>
          ))}
          <Card className="border-border/70 md:col-span-3">
            <CardHeader>
              <CardTitle>Operations</CardTitle>
              <CardDescription>
                Monitor infrastructure and service connectivity
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
              <Link
                href="/ml"
                className={LINK_HIGHLIGHT}
              >
                Machine learning jobs
              </Link>
              <Link
                href="/mlops"
                className={LINK_HIGHLIGHT}
              >
                MLOps registry
              </Link>
              <Link
                href="/scenarios"
                className={LINK_HIGHLIGHT}
              >
                Policy scenario explorer
              </Link>
              <Link
                href="/health"
                className={LINK_HIGHLIGHT}
              >
                System health dashboard
              </Link>
              <Link
                href="/tests"
                className={LINK_HIGHLIGHT}
              >
                API test pages
              </Link>
              <Link
                href="/catalog"
                className={LINK_HIGHLIGHT}
              >
                Open data catalog
              </Link>
              <Link
                href="/map"
                className={LINK_HIGHLIGHT}
              >
                Environmental layers map
              </Link>
              <Link
                href="/flow-test"
                className={LINK_HIGHLIGHT}
              >
                NGSI-LD flow test
              </Link>
            </CardContent>
          </Card>
        </section>
      </main>
    </div>
  );
}
