import { ML_JOB_SECTIONS } from "@/lib/ml-jobs";
import type { MlArtifactStatus, MlJobAction } from "@/lib/ml-types";

export type MlWizardStepId = "dataset" | "train" | "evaluate" | "score";

export type MlWizardStepDef = {
  id: MlWizardStepId;
  tKey: string;
  tDescKey: string;
  primaryActionIds: string[];
  advancedActionIds: string[];
  artifactIds: MlArtifactStatus["id"][];
};

export const ML_WIZARD_STEPS: MlWizardStepDef[] = [
  {
    id: "dataset",
    tKey: "wizard_step_dataset",
    tDescKey: "wizard_step_dataset_desc",
    primaryActionIds: ["build-dataset"],
    advancedActionIds: [],
    artifactIds: ["dataset"],
  },
  {
    id: "train",
    tKey: "wizard_step_train",
    tDescKey: "wizard_step_train_desc",
    primaryActionIds: ["train-lstm", "train-random-forest"],
    advancedActionIds: ["tune-lstm"],
    artifactIds: ["lstm", "random-forest"],
  },
  {
    id: "evaluate",
    tKey: "wizard_step_evaluate",
    tDescKey: "wizard_step_evaluate_desc",
    primaryActionIds: ["evaluate-lstm", "evaluate-random-forest"],
    advancedActionIds: ["backtest-lstm"],
    artifactIds: ["lstm", "random-forest"],
  },
  {
    id: "score",
    tKey: "wizard_step_score",
    tDescKey: "wizard_step_score_desc",
    primaryActionIds: ["score-random-forest"],
    advancedActionIds: [],
    artifactIds: ["random-forest"],
  },
];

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

const ACTION_INDEX = (() => {
  const map = new Map<string, MlJobAction>();
  for (const section of ML_JOB_SECTIONS) {
    for (const action of section.actions) {
      map.set(action.id, action);
    }
  }
  return map;
})();

export function findMlAction(actionId: string): MlJobAction | undefined {
  return ACTION_INDEX.get(actionId);
}

export function artifactIdForAction(
  actionId: string,
): MlArtifactStatus["id"] | null {
  return ACTION_ARTIFACT_MAP[actionId] ?? null;
}

function artifactReady(
  statuses: MlArtifactStatus[],
  id: MlArtifactStatus["id"],
): boolean {
  return statuses.find((item) => item.id === id)?.status.exists === true;
}

/** Whether a wizard step's prerequisite artifacts exist. */
export function isWizardStepComplete(
  stepId: MlWizardStepId,
  statuses: MlArtifactStatus[],
): boolean {
  switch (stepId) {
    case "dataset":
      return artifactReady(statuses, "dataset");
    case "train":
      return (
        artifactReady(statuses, "lstm") &&
        artifactReady(statuses, "random-forest")
      );
    case "evaluate":
      // Evaluate is optional once models exist; treat as complete when trained.
      return (
        artifactReady(statuses, "lstm") &&
        artifactReady(statuses, "random-forest")
      );
    case "score":
      return artifactReady(statuses, "random-forest");
    default:
      return false;
  }
}

/** Whether the operator can open/run this step. */
export function isWizardStepUnlocked(
  stepId: MlWizardStepId,
  statuses: MlArtifactStatus[],
): boolean {
  switch (stepId) {
    case "dataset":
      return true;
    case "train":
      return artifactReady(statuses, "dataset");
    case "evaluate":
      return (
        artifactReady(statuses, "lstm") ||
        artifactReady(statuses, "random-forest")
      );
    case "score":
      return artifactReady(statuses, "random-forest");
    default:
      return false;
  }
}

export function initialWizardStep(
  statuses: MlArtifactStatus[],
): MlWizardStepId {
  for (const step of ML_WIZARD_STEPS) {
    if (!isWizardStepComplete(step.id, statuses)) {
      return step.id;
    }
  }
  return "score";
}

export function nextWizardStep(
  current: MlWizardStepId,
): MlWizardStepId | null {
  const index = ML_WIZARD_STEPS.findIndex((step) => step.id === current);
  if (index < 0 || index >= ML_WIZARD_STEPS.length - 1) {
    return null;
  }
  return ML_WIZARD_STEPS[index + 1]!.id;
}

export function prevWizardStep(
  current: MlWizardStepId,
): MlWizardStepId | null {
  const index = ML_WIZARD_STEPS.findIndex((step) => step.id === current);
  if (index <= 0) {
    return null;
  }
  return ML_WIZARD_STEPS[index - 1]!.id;
}
