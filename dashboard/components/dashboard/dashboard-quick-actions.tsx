"use client";

import type { LucideIcon } from "lucide-react";
import {
  BarChart3,
  BookOpen,
  ClipboardCheck,
  Layers,
  ListTodo,
  Map as MapIcon,
  TriangleAlert,
  Wrench,
} from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

import { cn } from "@/lib/utils";
import { userIsAdmin } from "@/lib/roles";
import type { AuthUser } from "@/lib/session";

type QuickAction = {
  href: string;
  icon: LucideIcon;
  labelKey: string;
  adminOnly?: boolean;
};

const ACTIONS: QuickAction[] = [
  { href: "/map", icon: Layers, labelKey: "quick_map" },
  { href: "/analytics", icon: BarChart3, labelKey: "quick_analytics" },
  { href: "/scenarios", icon: MapIcon, labelKey: "quick_scenarios" },
  { href: "/alerts", icon: TriangleAlert, labelKey: "quick_alerts" },
  { href: "/proposals", icon: ClipboardCheck, labelKey: "quick_proposals" },
  { href: "/catalog", icon: BookOpen, labelKey: "quick_catalog" },
  { href: "/tools", icon: Wrench, labelKey: "quick_tools", adminOnly: true },
  { href: "/jobs", icon: ListTodo, labelKey: "quick_jobs", adminOnly: true },
];

type DashboardQuickActionsProps = {
  user: AuthUser;
};

export function DashboardQuickActions({ user }: DashboardQuickActionsProps) {
  const t = useTranslations("dashboard");
  const isAdmin = userIsAdmin(user.roles);
  const visible = ACTIONS.filter((action) => !action.adminOnly || isAdmin);

  return (
    <section className="space-y-3">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
        {t("quick_actions_title")}
      </h2>
      <div className="flex flex-wrap gap-2">
        {visible.map((action) => {
          const Icon = action.icon;
          return (
            <Link
              key={action.href}
              href={action.href}
              className={cn(
                "inline-flex items-center gap-2 rounded-lg border border-border/70 bg-card/60 px-3 py-2",
                "text-sm font-medium text-foreground shadow-sm transition-colors",
                "hover:border-primary/35 hover:bg-primary/5",
              )}
            >
              <Icon className="size-4 shrink-0 text-primary" aria-hidden />
              {t(action.labelKey)}
            </Link>
          );
        })}
      </div>
    </section>
  );
}