import { redirect } from "next/navigation";

import { DashboardHeader } from "@/components/dashboard/dashboard-header";
import { HealthPanel } from "@/components/health/health-panel";
import { checkPlatformHealth } from "@/lib/health";
import { getCurrentUser } from "@/lib/session";

export default async function HealthPage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login?next=/health");
  }

  const health = await checkPlatformHealth();

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <DashboardHeader user={user} activePath="/health" />
      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-8 sm:px-6">
        <HealthPanel initialHealth={health} />
      </main>
    </div>
  );
}
