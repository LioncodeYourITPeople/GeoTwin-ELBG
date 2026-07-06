/** Form defaults and serialization for ML job actions. */

export const ML_PILOT_CASES = ["nestos", "sandanski"] as const;

export type MlPilotCase = (typeof ML_PILOT_CASES)[number];

export type BuildDatasetForm = {
  pilot_cases: MlPilotCase[];
  freq: string;
  strict_quality: boolean;
};

export type TrainLstmForm = {
  lookback_steps: number;
  forecast_steps: number;
  max_epochs: number;
};

export type TuneLstmForm = {
  tune_epochs: number;
  tune_patience: number;
};

export type TrainRandomForestForm = {
  n_estimators: number;
  max_depth: number;
  random_state: number;
};

export type ScoreRandomForestForm = {
  split: "train" | "val" | "test";
};

export type MlFormValues =
  | BuildDatasetForm
  | TrainLstmForm
  | TuneLstmForm
  | TrainRandomForestForm
  | ScoreRandomForestForm
  | Record<string, never>;

export const ML_FORM_DEFAULTS: Record<string, MlFormValues> = {
  "build-dataset": {
    pilot_cases: ["nestos", "sandanski"],
    freq: "6h",
    strict_quality: false,
  },
  "train-lstm": {
    lookback_steps: 24,
    forecast_steps: 12,
    max_epochs: 100,
  },
  "tune-lstm": {
    tune_epochs: 50,
    tune_patience: 8,
  },
  "train-random-forest": {
    n_estimators: 200,
    max_depth: 12,
    random_state: 42,
  },
  "score-random-forest": {
    split: "test",
  },
};

export function getDefaultFormValues(actionId: string): MlFormValues {
  return ML_FORM_DEFAULTS[actionId] ?? {};
}

export function serializeFormBody(actionId: string, values: MlFormValues): string {
  if (actionId === "build-dataset") {
    const form = values as BuildDatasetForm;
    return JSON.stringify({
      pilot_cases: form.pilot_cases,
      freq: form.freq,
      strict_quality: form.strict_quality,
    });
  }
  if (actionId === "train-lstm") {
    return JSON.stringify(values as TrainLstmForm);
  }
  if (actionId === "tune-lstm") {
    return JSON.stringify(values as TuneLstmForm);
  }
  if (actionId === "train-random-forest") {
    return JSON.stringify(values as TrainRandomForestForm);
  }
  if (actionId === "score-random-forest") {
    return JSON.stringify(values as ScoreRandomForestForm);
  }
  return "{}";
}

export function actionHasForm(actionId: string): boolean {
  return actionId in ML_FORM_DEFAULTS;
}
