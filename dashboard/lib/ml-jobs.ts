import type { MlJobSection } from "@/lib/ml-types";

const EMPTY_BODY = "{}";

const LSTM_TRAIN_BODY = JSON.stringify(
  {
    lookback_steps: 24,
    forecast_steps: 12,
    max_epochs: 100,
  },
  null,
  2,
);

const LSTM_TUNE_BODY = JSON.stringify(
  {
    tune_epochs: 50,
    tune_patience: 8,
  },
  null,
  2,
);

const BUILD_DATASET_BODY = JSON.stringify(
  {
    pilot_cases: ["nestos", "sandanski"],
    freq: "6h",
    strict_quality: false,
  },
  null,
  2,
);

const RF_TRAIN_BODY = JSON.stringify(
  {
    n_estimators: 200,
    max_depth: 12,
    random_state: 42,
  },
  null,
  2,
);

const RF_SCORE_BODY = JSON.stringify({ split: "test" }, null, 2);

export const ML_STATUS_ENDPOINTS = [
  {
    id: "dataset" as const,
    label: "Training dataset",
    description: "Parquet splits and dataset manifest",
    path: "/api/ml/datasets/status",
  },
  {
    id: "lstm" as const,
    label: "LSTM forecaster",
    description: "Encoder-decoder pollution forecast model",
    path: "/api/ml/models/lstm/status",
  },
  {
    id: "random-forest" as const,
    label: "Random Forest risk classifier",
    description: "Health risk levels and red-zone scoring",
    path: "/api/ml/models/random-forest/status",
  },
];

export const ML_JOB_SECTIONS: MlJobSection[] = [
  {
    id: "dataset",
    title: "Dataset pipeline",
    description: "Build unified training parquet from ingested sources.",
    actions: [
      {
        id: "build-dataset",
        label: "Build training dataset",
        description: "Assemble train/val/test splits from air quality, CAMS, Sentinel, OSM, Eurostat.",
        method: "POST",
        path: "/api/ml/datasets/build",
        body: BUILD_DATASET_BODY,
        minRole: "admin",
        slow: true,
      },
    ],
  },
  {
    id: "lstm",
    title: "LSTM forecasting",
    description: "48–72 hour multi-horizon pollution forecasts.",
    actions: [
      {
        id: "train-lstm",
        label: "Train LSTM",
        description: "Train, evaluate, and export the forecaster bundle.",
        method: "POST",
        path: "/api/ml/models/lstm/train",
        body: LSTM_TRAIN_BODY,
        minRole: "admin",
        slow: true,
      },
      {
        id: "tune-lstm",
        label: "Tune LSTM",
        description: "Grid search hyperparameters, then evaluate and export.",
        method: "POST",
        path: "/api/ml/models/lstm/tune",
        body: LSTM_TUNE_BODY,
        minRole: "admin",
        slow: true,
      },
      {
        id: "evaluate-lstm",
        label: "Evaluate LSTM",
        description: "Evaluate a trained model on train/val/test splits.",
        method: "POST",
        path: "/api/ml/models/lstm/evaluate",
        body: EMPTY_BODY,
        minRole: "admin",
        slow: true,
      },
      {
        id: "backtest-lstm",
        label: "Backtest LSTM",
        description: "Rolling-origin backtest on the held-out test split.",
        method: "POST",
        path: "/api/ml/models/lstm/backtest",
        body: EMPTY_BODY,
        minRole: "admin",
        slow: true,
      },
    ],
  },
  {
    id: "random-forest",
    title: "Random Forest risk classification",
    description: "Convert pollution context into low/moderate/high health risk levels.",
    actions: [
      {
        id: "train-random-forest",
        label: "Train risk classifier",
        description: "Fit Random Forest on rule-derived health risk labels.",
        method: "POST",
        path: "/api/ml/models/random-forest/train",
        body: RF_TRAIN_BODY,
        minRole: "admin",
        slow: true,
      },
      {
        id: "evaluate-random-forest",
        label: "Evaluate classifier",
        description: "Classification metrics on train/val/test splits.",
        method: "POST",
        path: "/api/ml/models/random-forest/evaluate",
        body: EMPTY_BODY,
        minRole: "admin",
      },
      {
        id: "score-random-forest",
        label: "Score red zones",
        description: "Export vulnerability scores and red_zones.geojson.",
        method: "POST",
        path: "/api/ml/models/random-forest/score",
        body: RF_SCORE_BODY,
        minRole: "admin",
      },
    ],
  },
];
