import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { loadDashboardStats } from "@/lib/dashboard-stats";
import { getCurrentUser } from "@/lib/session";

export default async function HomePage() {
  const user = await getCurrentUser();
  const stats = await loadDashboardStats();

  if (!user) {
    return null;
  }

  return <DashboardShell user={user} stats={stats} />;
}
