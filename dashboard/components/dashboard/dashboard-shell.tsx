"use client";

import { BarChart3, BookOpen, LayoutDashboard, Leaf, Map as MapIcon, Sparkles } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

import { DashboardStats } from "@/components/dashboard/dashboard-stats";
import { PageHeader } from "@/components/page-header";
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

export function DashboardShell({ user, stats }: DashboardShellProps) {
  const t = useTranslations("dashboard");
  const displayName =
    user.name ?? user.username ?? user.email ?? t("geotwin_user");

  const serviceCards = [
    {
      title: t("env_risk_title"),
      description: t("env_risk_desc"),
      icon: Sparkles,
      href: "/ml",
      cta: t("env_risk_cta"),
    },
    {
      title: t("policy_title"),
      description: t("policy_desc"),
      icon: MapIcon,
      href: "/scenarios",
      cta: t("policy_cta"),
    },
    {
      title: t("sensitivity_title"),
      description: t("sensitivity_desc"),
      icon: BarChart3,
      href: "/scenarios/sensitivity",
      cta: t("sensitivity_cta"),
    },
    {
      title: t("indicators_title"),
      description: t("indicators_desc"),
      icon: Leaf,
      href: "/map",
      cta: t("indicators_cta"),
    },
    {
      title: t("user_guides_title"),
      description: t("user_guides_desc"),
      icon: BookOpen,
      href: "/help",
      cta: t("user_guides_cta"),
    },
  ];

  return (
    <>
      <PageHeader
        icon={LayoutDashboard}
        title={t("welcome_back", { name: displayName.split(" ")[0] })}
        description={t("description")}
      />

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
