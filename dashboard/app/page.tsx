import { redirect } from "next/navigation";

import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { loadDashboardStats } from "@/lib/dashboard-stats";
import { getCurrentUser } from "@/lib/session";

export default async function HomePage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login");
  }

  const stats = await loadDashboardStats();

  return <DashboardShell user={user} stats={stats} />;
}
