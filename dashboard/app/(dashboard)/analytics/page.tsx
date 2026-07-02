import { AnalyticsDashboard } from "@/components/analytics/analytics-dashboard";
import { loadMunicipalReports, loadPlatformAnalytics } from "@/lib/analytics";
import { checkPlatformHealth } from "@/lib/health";
import { getCurrentUser } from "@/lib/session";

export default async function AnalyticsPage() {
  const user = await getCurrentUser();
  if (!user) {
    return null;
  }

  const [{ analytics, error }, health, reports] = await Promise.all([
    loadPlatformAnalytics(),
    checkPlatformHealth(),
    loadMunicipalReports(),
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
