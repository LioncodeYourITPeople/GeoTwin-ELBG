import { redirect } from "next/navigation";

import { DashboardHeader } from "@/components/dashboard/dashboard-header";
import { ScenariosPanel } from "@/components/scenarios/scenarios-panel";
import { backendJson } from "@/lib/backend";
import type {
  InterventionTypeListResponse,
  ScenarioRunListResponse,
} from "@/lib/scenario-types";
import { getCurrentUser } from "@/lib/session";

export default async function ScenariosPage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login?next=/scenarios");
  }

  const [interventionsResponse, runsResponse] = await Promise.all([
    backendJson<InterventionTypeListResponse>(
      "/api/ml/scenarios/interventions",
    ).catch(() => ({ interventions: [] })),
    backendJson<ScenarioRunListResponse>("/api/ml/scenarios/runs").catch(() => ({
      runs: [],
    })),
  ]);

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <DashboardHeader user={user} activePath="/scenarios" />
      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-8 sm:px-6">
        <ScenariosPanel
          initialInterventions={interventionsResponse.interventions}
          initialRuns={runsResponse.runs}
          userRoles={user.roles}
        />
      </main>
    </div>
  );
}
