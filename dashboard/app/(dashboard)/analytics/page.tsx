import { AnalyticsDashboard } from "@/components/analytics/analytics-dashboard";
import { loadMunicipalReports, loadPlatformAnalytics } from "@/lib/analytics";
import { checkPlatformHealth } from "@/lib/health";
import { getCurrentUser } from "@/lib/session";

export default async function AnalyticsPage() {
  const user = await getCurrentUser();

  if (!user) {
    return null;
  }

  const [{ analytics, error }, reports, health] = await Promise.all([
    loadPlatformAnalytics(),
    loadMunicipalReports(),
    checkPlatformHealth(),
  ]);

  return (
    <AnalyticsDashboard
      analytics={analytics}
      health={health}
      user={user}
      reports={reports}
      loadError={error}
    />
  );
}
