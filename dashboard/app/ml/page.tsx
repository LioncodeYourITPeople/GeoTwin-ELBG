import { redirect } from "next/navigation";

import { DashboardHeader } from "@/components/dashboard/dashboard-header";
import { MlPanel } from "@/components/ml/ml-panel";
import { backendJson } from "@/lib/backend";
import { ML_STATUS_ENDPOINTS } from "@/lib/ml-jobs";
import type {
  ArtifactStatusResponse,
  MlArtifactStatus,
  MlJobListResponse,
} from "@/lib/ml-types";
import { getCurrentUser } from "@/lib/session";

async function loadArtifactStatus(
  endpoint: (typeof ML_STATUS_ENDPOINTS)[number],
): Promise<MlArtifactStatus> {
  try {
    const status = await backendJson<ArtifactStatusResponse>(endpoint.path);
    return {
      id: endpoint.id,
      label: endpoint.label,
      description: endpoint.description,
      status,
    };
  } catch {
    return {
      id: endpoint.id,
      label: endpoint.label,
      description: endpoint.description,
      status: {
        path: endpoint.path,
        exists: false,
        data: null,
      },
    };
  }
}

export default async function MlPage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login?next=/ml");
  }

  const [jobsResponse, ...statuses] = await Promise.all([
    backendJson<MlJobListResponse>("/api/ml/jobs"),
    ...ML_STATUS_ENDPOINTS.map((endpoint) => loadArtifactStatus(endpoint)),
  ]);

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <DashboardHeader user={user} activePath="/ml" />
      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-8 sm:px-6">
        <MlPanel
          initialJobs={jobsResponse.jobs}
          initialStatuses={statuses}
          userRoles={user.roles}
        />
      </main>
    </div>
  );
}
