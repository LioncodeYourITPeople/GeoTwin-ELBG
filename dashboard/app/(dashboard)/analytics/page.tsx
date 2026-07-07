import { AnalyticsPageClient } from "@/components/analytics/analytics-page-client";
import { getCurrentUser } from "@/lib/session";

export default async function AnalyticsPage() {
  const user = await getCurrentUser();

  if (!user) {
    return null;
  }

  return <AnalyticsPageClient user={user} />;
}
