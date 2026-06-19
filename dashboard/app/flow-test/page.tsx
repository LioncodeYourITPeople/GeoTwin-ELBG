import { redirect } from "next/navigation";

import { DashboardHeader } from "@/components/dashboard/dashboard-header";
import { FlowTestPanel } from "@/components/flow-test/flow-test-panel";
import { backendJson } from "@/lib/backend";
import type {
  HistorizationStatus,
  ObservationHistoryResponse,
} from "@/lib/ngsi-types";
import { getCurrentUser } from "@/lib/session";

export default async function FlowTestPage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login?next=/flow-test");
  }

  let historization: HistorizationStatus | null = null;
  let history: ObservationHistoryResponse["items"] = [];

  try {
    historization = await backendJson<HistorizationStatus>(
      "/api/ngsi-ld/historization",
    );
    const historyResponse = await backendJson<ObservationHistoryResponse>(
      "/api/ngsi-ld/history?limit=8&entity_type=AirQualityObserved",
    );
    history = historyResponse.items;
  } catch {
    historization = null;
    history = [];
  }

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <DashboardHeader user={user} activePath="/flow-test" />
      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-8 sm:px-6">
        <FlowTestPanel
          initialHistorization={historization}
          initialHistory={history}
        />
      </main>
    </div>
  );
}
