import { AlertsPanel } from "@/components/alerts/alerts-panel";
import { backendJson } from "@/lib/backend";
import type { ActiveAlertListResponse } from "@/lib/alert-types";

export default async function AlertsPage() {
  const response = await backendJson<ActiveAlertListResponse>(
    "/api/alerts/active",
  ).catch(() => ({ items: [], total: 0 }));

  return <AlertsPanel initialAlerts={response.items} />;
}
