import { ScenariosPanel } from "@/components/scenarios/scenarios-panel";
import { backendJson } from "@/lib/backend";
import type {
  InterventionTypeListResponse,
  ScenarioRunListResponse,
} from "@/lib/scenario-types";
import { getCurrentUser } from "@/lib/session";

export default async function ScenariosPage() {
  const user = await getCurrentUser();
  const [interventionsResponse, runsResponse] = await Promise.all([
    backendJson<InterventionTypeListResponse>(
      "/api/ml/scenarios/interventions",
    ).catch(() => ({ interventions: [] })),
    backendJson<ScenarioRunListResponse>("/api/ml/scenarios/runs").catch(() => ({
      runs: [],
    })),
  ]);

  return (
    <ScenariosPanel
      initialInterventions={interventionsResponse.interventions}
      initialRuns={runsResponse.runs}
      user={user}
    />
  );
}
