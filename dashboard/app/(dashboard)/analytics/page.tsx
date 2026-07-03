import { AnalyticsDashboardClient } from "@/components/analytics/analytics-dashboard-client";
import { getCurrentUser } from "@/lib/session";

export default async function AnalyticsPage() {
  const user = await getCurrentUser();

  if (!user) {
    return null;
  }

  return <AnalyticsDashboardClient user={user} />;
}
