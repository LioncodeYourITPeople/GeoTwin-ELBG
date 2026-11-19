"use client";

import { DashboardGlance } from "@/components/dashboard/dashboard-glance";
import { DashboardHomeHero } from "@/components/dashboard/dashboard-home-hero";
import { DashboardQuickActions } from "@/components/dashboard/dashboard-quick-actions";
import { DashboardServiceCards } from "@/components/dashboard/dashboard-service-cards";
import { DashboardStats } from "@/components/dashboard/dashboard-stats";
import type { DashboardStats as DashboardStatsData } from "@/lib/dashboard-stats-types";
import type { PlatformHealth } from "@/lib/health-types";
import { userIsAdmin } from "@/lib/roles";
import type { AuthUser } from "@/lib/session";

type DashboardShellProps = {
  user: AuthUser;
  stats: DashboardStatsData;
  healthOverall?: PlatformHealth["overall"] | null;
};

export function DashboardShell({ user, stats, healthOverall }: DashboardShellProps) {
  const showAdminHealth = userIsAdmin(user.roles) && healthOverall != null;

  return (
    <div className="space-y-10 pb-4">
      <DashboardHomeHero
        user={user}
        healthOverall={showAdminHealth ? healthOverall : null}
      />
      <DashboardQuickActions user={user} />
      <DashboardGlance groups={stats.groups} />
      <DashboardServiceCards />
      <DashboardStats groups={stats.groups} />
    </div>
  );
}