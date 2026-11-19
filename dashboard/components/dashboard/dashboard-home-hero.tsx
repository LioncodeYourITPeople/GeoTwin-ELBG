"use client";

import { Activity, LayoutDashboard } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

import { buttonVariants } from "@/components/ui/button-variants";
import {
  ACCOUNT_TYPE_TKEYS,
  PROFILE_DESC_TKEYS,
  getDashboardProfile,
} from "@/lib/roles";
import { municipalityLabel } from "@/lib/pilots";
import { cn } from "@/lib/utils";
import type { PlatformHealth } from "@/lib/health-types";
import type { AuthUser } from "@/lib/session";

type DashboardHomeHeroProps = {
  user: AuthUser;
  healthOverall?: PlatformHealth["overall"] | null;
};

const HEALTH_CHIP: Record<
  NonNullable<PlatformHealth["overall"]>,
  string
> = {
  healthy:
    "border-emerald-500/40 bg-emerald-500/10 text-emerald-900 dark:text-emerald-300",
  degraded:
    "border-amber-500/40 bg-amber-500/10 text-amber-950 dark:text-amber-200",
  unhealthy:
    "border-destructive/40 bg-destructive/10 text-red-900 dark:text-red-300",
};

export function DashboardHomeHero({ user, healthOverall }: DashboardHomeHeroProps) {
  const t = useTranslations("dashboard");
  const tRoles = useTranslations("roles");
  const tHealth = useTranslations("health");
  const displayName =
    user.name ?? user.username ?? user.email ?? t("geotwin_user");
  const firstName = displayName.split(/\s+/)[0] ?? displayName;
  const profile = getDashboardProfile(user.roles);
  const accountKey = ACCOUNT_TYPE_TKEYS[profile];
  const pilotLabel =
    profile === "admin"
      ? t("all_pilots")
      : municipalityLabel(user.pilotCase ?? user.realm);

  return (
    <section
      className={cn(
        "relative overflow-hidden rounded-2xl border border-border/60",
        "bg-gradient-to-br from-primary/[0.07] via-card to-emerald-500/[0.06]",
        "px-6 py-8 shadow-sm sm:px-8 sm:py-10",
      )}
    >
      <div
        className="pointer-events-none absolute -right-16 -top-20 size-56 rounded-full bg-primary/10 blur-3xl"
        aria-hidden
      />
      <div
        className="pointer-events-none absolute -bottom-24 left-1/3 size-40 rounded-full bg-emerald-500/10 blur-3xl"
        aria-hidden
      />

      <div className="relative flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-border/80 bg-background/80 px-2.5 py-0.5 text-xs font-medium text-foreground backdrop-blur-sm">
              <LayoutDashboard className="size-3.5 text-primary" aria-hidden />
              {t(accountKey)}
            </span>
            <span className="rounded-full border border-border/80 bg-background/70 px-2.5 py-0.5 text-xs text-muted-foreground backdrop-blur-sm">
              {pilotLabel}
            </span>
            {healthOverall ? (
              <span
                className={cn(
                  "rounded-full border px-2.5 py-0.5 text-xs font-medium",
                  HEALTH_CHIP[healthOverall],
                )}
              >
                {healthOverall === "healthy"
                  ? tHealth("all_operational")
                  : healthOverall === "degraded"
                    ? tHealth("degraded")
                    : tHealth("unhealthy")}
              </span>
            ) : null}
          </div>
          <div className="space-y-2">
            <h1 className="page-title-accent text-3xl font-semibold tracking-tight sm:text-4xl">
              {t("welcome_back", { name: firstName })}
            </h1>
            <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">
              {tRoles(PROFILE_DESC_TKEYS[profile])}
            </p>
          </div>
        </div>
        {healthOverall != null ? (
          <Link
            href="/health"
            className={buttonVariants({ variant: "outline", size: "sm" })}
          >
            <Activity className="size-4" aria-hidden />
            {t("hero_health_link")}
          </Link>
        ) : null}
      </div>
    </section>
  );
}