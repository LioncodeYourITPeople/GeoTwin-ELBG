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
    <div
      className="flex min-h-0 flex-1 flex-col"
      data-mlops-ui="v2-mlflow"
    >
      <MlOpsPanel
        initialRuns={runsResponse.runs}
        initialRegistry={initialRegistry}
        userRoles={user?.roles ?? []}
      />
    </div>
  );
}
