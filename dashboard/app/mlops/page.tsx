import { redirect } from "next/navigation";

import { DashboardHeader } from "@/components/dashboard/dashboard-header";
import { MlOpsPanel } from "@/components/ml/ml-ops-panel";
import { backendJson } from "@/lib/backend";
import { MLOPS_MODELS } from "@/lib/ml-ops";
import type {
  MlRunListResponse,
  ModelVersionListResponse,
} from "@/lib/ml-ops-types";
import { getCurrentUser } from "@/lib/session";

async function loadVersions(modelName: string) {
  try {
    const response = await backendJson<ModelVersionListResponse>(
      `/api/ml/ops/models/${encodeURIComponent(modelName)}/versions`,
    );
    return response.versions;
  } catch {
    return [];
  }
}

export default async function MlOpsPage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login?next=/mlops");
  }

  const [runsResponse, ...versionLists] = await Promise.all([
    backendJson<MlRunListResponse>("/api/ml/ops/runs").catch(() => ({
      runs: [],
    })),
    ...MLOPS_MODELS.map((model) => loadVersions(model.id)),
  ]);

  const initialRegistry: Record<string, (typeof versionLists)[number]> = {};
  MLOPS_MODELS.forEach((model, index) => {
    initialRegistry[model.id] = versionLists[index] ?? [];
  });

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <DashboardHeader user={user} activePath="/mlops" />
      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-8 sm:px-6">
        <MlOpsPanel
          initialRuns={runsResponse.runs}
          initialRegistry={initialRegistry}
          userRoles={user.roles}
        />
      </main>
    </div>
  );
}
