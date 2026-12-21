import type { MlOpsModelInfo } from "@/lib/ml-ops-types";

export const MLOPS_MODELS: MlOpsModelInfo[] = [
  {
    id: "lstm-forecast",
    label: "LSTM forecaster",
    tKey: "lstm_label",
    description: "48–72 h neighbourhood-scale pm25 / no2 / pm10 / o3 forecasts",
    tDescKey: "lstm_desc",
    metricLabel: "Val RMSE",
    tMetricKey: "lstm_metric",
    metricKey: "best_val_rmse",
  },
  {
    id: "random-forest-risk",
    label: "Random Forest risk",
    tKey: "rf_label",
    description: "Health risk levels and red-zone classification",
    tDescKey: "rf_desc",
    metricLabel: "Val accuracy",
    tMetricKey: "rf_metric",
    metricKey: "val_accuracy",
  },
];

export const MLOPS_EXPERIMENTS = [
  { id: "lstm-forecast", label: "LSTM forecast", tKey: "lstm_forecast" },
  { id: "random-forest-risk", label: "Random Forest risk", tKey: "rf_risk" },
] as const;

export const MLOPS_STAGES = ["none", "staging", "production", "archived"] as const;

export type MlOpsStage = (typeof MLOPS_STAGES)[number];
