import type { MlOpsModelInfo } from "@/lib/ml-ops-types";

export const MLOPS_MODELS: MlOpsModelInfo[] = [
  {
    id: "lstm-forecast",
    label: "LSTM forecaster",
    description: "48–72 h neighbourhood-scale pm25 / no2 forecasts",
    metricLabel: "Val RMSE",
    metricKey: "best_val_rmse",
  },
  {
    id: "random-forest-risk",
    label: "Random Forest risk",
    description: "Health risk levels and red-zone classification",
    metricLabel: "Val accuracy",
    metricKey: "val_accuracy",
  },
];

export const MLOPS_EXPERIMENTS = [
  { id: "lstm-forecast", label: "LSTM forecast" },
  { id: "random-forest-risk", label: "Random Forest risk" },
] as const;

export const MLOPS_STAGES = ["none", "staging", "production", "archived"] as const;

export type MlOpsStage = (typeof MLOPS_STAGES)[number];
