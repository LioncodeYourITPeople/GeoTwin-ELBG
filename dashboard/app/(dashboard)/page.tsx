import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { loadDashboardStats } from "@/lib/dashboard-stats";
import { checkPlatformHealth } from "@/lib/health";
import { getCurrentUser } from "@/lib/session";
import { userIsAdmin } from "@/lib/roles";

export default async function HomePage() {
  const user = await getCurrentUser();
  const stats = await loadDashboardStats();
  let healthOverall = null;
  if (user && userIsAdmin(user.roles)) {
    try {
      const health = await checkPlatformHealth();
      healthOverall = health.overall;
    } catch {
      healthOverall = null;
    }
  }

  if (!user) {
    return null;
  }

  return (
    <DashboardShell user={user} stats={stats} healthOverall={healthOverall} />
  );
}
