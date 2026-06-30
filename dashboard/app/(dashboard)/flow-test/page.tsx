import { FlowTestPanel } from "@/components/flow-test/flow-test-panel";
import { backendJson } from "@/lib/backend";
import type {
  HistorizationStatus,
  ObservationHistoryResponse,
} from "@/lib/ngsi-types";

export default async function FlowTestPage() {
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
    <FlowTestPanel
      initialHistorization={historization}
      initialHistory={history}
    />
  );
}
