import { SensitivityPanel } from "@/components/scenarios/sensitivity-panel";
import { backendJson } from "@/lib/backend";
import type {
  InterventionTypeListResponse,
  SensitivityStudyListResponse,
} from "@/lib/scenario-types";

export default async function SensitivityPage() {
  const [interventionsResponse, studiesResponse] = await Promise.all([
    backendJson<InterventionTypeListResponse>(
      "/api/ml/scenarios/interventions",
    ).catch(() => ({ interventions: [] })),
    backendJson<SensitivityStudyListResponse>(
      "/api/ml/scenarios/sensitivity/studies",
    ).catch(() => ({ studies: [] })),
  ]);

  return (
    <SensitivityPanel
      interventionTypes={interventionsResponse.interventions}
      initialStudies={studiesResponse.studies}
      showPageHeader
    />
  );
}
