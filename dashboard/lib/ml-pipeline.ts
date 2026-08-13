import type { MlArtifactStatus } from "@/lib/ml-types";

export type MlPipelineTab = "dataset" | "lstm" | "random-forest";

export type MlPipelineStep = {
  id: MlPipelineTab;
  ready: boolean;
  fetchFailed: boolean;
};

export type MlPipelineState = {
  steps: MlPipelineStep[];
  /** First incomplete step that is actionable (not a status fetch failure). */
  nextTab: MlPipelineTab | null;
  /** True when the first incomplete step failed to load status (retry instead of run). */
  nextNeedsRetry: boolean;
  allReady: boolean;
};

const PIPELINE_ORDER: MlPipelineTab[] = ["dataset", "lstm", "random-forest"];

const ACTION_ARTIFACT_MAP: Record<string, MlArtifactStatus["id"]> = {
  "build-dataset": "dataset",
  "train-lstm": "lstm",
  "tune-lstm": "lstm",
  "evaluate-lstm": "lstm",
  "backtest-lstm": "lstm",
  "train-random-forest": "random-forest",
  "evaluate-random-forest": "random-forest",
  "score-random-forest": "random-forest",
};

export function getMlPipelineState(
  statuses: MlArtifactStatus[],
): MlPipelineState {
  const byId = new Map(statuses.map((artifact) => [artifact.id, artifact]));

  const steps: MlPipelineStep[] = PIPELINE_ORDER.map((id) => {
    const artifact = byId.get(id);
    return {
      id,
      ready: artifact?.status.exists === true,
      fetchFailed: artifact?.fetchFailed === true,
    };
  });

  const allReady = steps.every((step) => step.ready);

  let nextTab: MlPipelineTab | null = null;
  let nextNeedsRetry = false;

  for (const step of steps) {
    if (step.ready) {
      continue;
    }
    if (step.fetchFailed) {
      nextNeedsRetry = true;
    } else {
      nextTab = step.id;
    }
    break;
  }

  return { steps, nextTab, nextNeedsRetry, allReady };
}

export function initialMlTab(statuses: MlArtifactStatus[]): string {
  const { nextTab, allReady } = getMlPipelineState(statuses);
  if (allReady || !nextTab) {
    return "dataset";
  }
  return nextTab;
}

export function artifactIdForAction(
  actionId: string,
): MlArtifactStatus["id"] | null {
  return ACTION_ARTIFACT_MAP[actionId] ?? null;
}
