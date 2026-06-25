import "server-only";

import { backendJson } from "@/lib/backend";
import type { DashboardStats } from "@/lib/dashboard-stats-types";

const EMPTY_STATS: DashboardStats = { groups: [] };

export async function loadDashboardStats(): Promise<DashboardStats> {
  try {
    return await backendJson<DashboardStats>("/api/platform/overview");
  } catch {
    return EMPTY_STATS;
  }
}
