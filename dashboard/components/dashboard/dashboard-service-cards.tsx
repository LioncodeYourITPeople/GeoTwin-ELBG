"use client";

import type { LucideIcon } from "lucide-react";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  Leaf,
  Map as MapIcon,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { highlightIconClass } from "@/lib/theme-highlights";
import { cn } from "@/lib/utils";

type ServiceCard = {
  titleKey: string;
  descKey: string;
  ctaKey: string;
  href: string;
  icon: LucideIcon;
  featured?: boolean;
};

const SERVICES: ServiceCard[] = [
  {
    titleKey: "indicators_title",
    descKey: "indicators_desc",
    ctaKey: "indicators_cta",
    href: "/map",
    icon: Leaf,
    featured: true,
  },
  {
    titleKey: "analytics_card_title",
    descKey: "analytics_card_desc",
    ctaKey: "analytics_card_cta",
    href: "/analytics",
    icon: BarChart3,
    featured: true,
  },
  {
    titleKey: "env_risk_title",
    descKey: "env_risk_desc",
    ctaKey: "env_risk_cta",
    href: "/ml",
    icon: Sparkles,
  },
  {
    titleKey: "policy_title",
    descKey: "policy_desc",
    ctaKey: "policy_cta",
    href: "/scenarios",
    icon: MapIcon,
  },
  {
    titleKey: "sensitivity_title",
    descKey: "sensitivity_desc",
    ctaKey: "sensitivity_cta",
    href: "/scenarios/sensitivity",
    icon: BarChart3,
  },
  {
    titleKey: "user_guides_title",
    descKey: "user_guides_desc",
    ctaKey: "user_guides_cta",
    href: "/help",
    icon: BookOpen,
  },
];

export function DashboardServiceCards() {
  const t = useTranslations("dashboard");

  return (
    <section className="space-y-4">
      <div className="space-y-1">
        <h2 className="text-xl font-semibold tracking-tight">{t("services_title")}</h2>
        <p className="text-sm text-muted-foreground">{t("services_description")}</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {SERVICES.map((service, index) => {
          const Icon = service.icon;
          return (
            <Link key={service.href + service.titleKey} href={service.href} className="group">
              <Card
                className={cn(
                  "h-full border-border/70 transition-all duration-200",
                  "hover:border-primary/40 hover:bg-muted/15 hover:shadow-md",
                  service.featured && "lg:col-span-1",
                )}
              >
                <CardHeader className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div
                      className={cn(
                        "flex size-10 items-center justify-center rounded-lg",
                        highlightIconClass(index),
                      )}
                    >
                      <Icon className="size-5" aria-hidden />
                    </div>
                    <ArrowRight
                      className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-primary"
                      aria-hidden
                    />
                  </div>
                  <CardTitle className="text-base leading-snug">{t(service.titleKey)}</CardTitle>
                  <CardDescription className="text-sm leading-relaxed">
                    {t(service.descKey)}
                  </CardDescription>
                  <span className="text-xs font-medium text-primary">{t(service.ctaKey)}</span>
                </CardHeader>
              </Card>
            </Link>
          );
        })}
      </div>
    </section>
  );
}