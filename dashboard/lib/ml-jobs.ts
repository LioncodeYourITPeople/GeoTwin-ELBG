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
    tKey: "training_dataset",
    description: "Parquet splits and dataset manifest",
    tDescKey: "training_dataset_desc",
    path: "/api/ml/datasets/status",
  },
  {
    id: "lstm" as const,
    label: "LSTM forecaster",
    tKey: "lstm_forecaster",
    description: "Encoder-decoder pollution forecast model",
    tDescKey: "lstm_forecaster_desc",
    path: "/api/ml/models/lstm/status",
  },
  {
    id: "random-forest" as const,
    label: "Random Forest risk classifier",
    tKey: "rf_classifier",
    description: "Health risk levels and red-zone scoring",
    tDescKey: "rf_classifier_desc",
    path: "/api/ml/models/random-forest/status",
  },
];

export const ML_JOB_SECTIONS: MlJobSection[] = [
  {
    id: "dataset",
    title: "Dataset pipeline",
    tKey: "dataset_pipeline",
    description: "Build unified training parquet from ingested sources.",
    tDescKey: "dataset_pipeline_desc",
    actions: [
      {
        id: "build-dataset",
        label: "Build training dataset",
        tKey: "build_dataset",
        description: "Assemble train/val/test splits from air quality, CAMS, Sentinel, OSM, Eurostat.",
        tDescKey: "build_dataset_desc",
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
    tKey: "lstm_forecasting",
    description: "48–72 hour multi-horizon pollution forecasts.",
    tDescKey: "lstm_forecasting_desc",
    actions: [
      {
        id: "train-lstm",
        label: "Train LSTM",
        tKey: "train_lstm",
        description: "Train, evaluate, and export the forecaster bundle.",
        tDescKey: "train_lstm_desc",
        method: "POST",
        path: "/api/ml/models/lstm/train",
        body: LSTM_TRAIN_BODY,
        minRole: "admin",
        slow: true,
      },
      {
        id: "tune-lstm",
        label: "Tune LSTM",
        tKey: "tune_lstm",
        description: "Grid search hyperparameters, then evaluate and export.",
        tDescKey: "tune_lstm_desc",
        method: "POST",
        path: "/api/ml/models/lstm/tune",
        body: LSTM_TUNE_BODY,
        minRole: "admin",
        slow: true,
      },
      {
        id: "evaluate-lstm",
        label: "Evaluate LSTM",
        tKey: "evaluate_lstm",
        description: "Evaluate a trained model on train/val/test splits.",
        tDescKey: "evaluate_lstm_desc",
        method: "POST",
        path: "/api/ml/models/lstm/evaluate",
        body: EMPTY_BODY,
        minRole: "admin",
        slow: true,
      },
      {
        id: "backtest-lstm",
        label: "Backtest LSTM",
        tKey: "backtest_lstm",
        description: "Rolling-origin backtest on the held-out test split.",
        tDescKey: "backtest_lstm_desc",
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
    tKey: "rf_classification",
    description: "Convert pollution context into low/moderate/high health risk levels.",
    tDescKey: "rf_classification_desc",
    actions: [
      {
        id: "train-random-forest",
        label: "Train risk classifier",
        tKey: "train_rf",
        description: "Fit Random Forest on rule-derived health risk labels.",
        tDescKey: "train_rf_desc",
        method: "POST",
        path: "/api/ml/models/random-forest/train",
        body: RF_TRAIN_BODY,
        minRole: "admin",
        slow: true,
      },
      {
        id: "evaluate-random-forest",
        label: "Evaluate classifier",
        tKey: "evaluate_rf",
        description: "Classification metrics on train/val/test splits.",
        tDescKey: "evaluate_rf_desc",
        method: "POST",
        path: "/api/ml/models/random-forest/evaluate",
        body: EMPTY_BODY,
        minRole: "admin",
      },
      {
        id: "score-random-forest",
        label: "Score red zones",
        tKey: "score_red_zones",
        description: "Export vulnerability scores and red_zones.geojson.",
        tDescKey: "score_red_zones_desc",
        method: "POST",
        path: "/api/ml/models/random-forest/score",
        body: RF_SCORE_BODY,
        minRole: "admin",
      },
    ],
  },
];
