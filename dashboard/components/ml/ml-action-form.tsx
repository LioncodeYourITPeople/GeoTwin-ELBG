"use client";

import { useTranslations } from "next-intl";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  ML_PILOT_CASES,
  type BuildDatasetForm,
  type MlFormValues,
  type ScoreRandomForestForm,
  type TrainLstmForm,
  type TrainRandomForestForm,
  type TuneLstmForm,
  actionHasForm,
} from "@/lib/ml-forms";
import { cn } from "@/lib/utils";

type MlActionFormProps = {
  actionId: string;
  values: MlFormValues;
  disabled?: boolean;
  onChange: (values: MlFormValues) => void;
};

function PilotCasePicker({
  selected,
  disabled,
  onChange,
}: {
  selected: string[];
  disabled?: boolean;
  onChange: (next: string[]) => void;
}) {
  const t = useTranslations("ml");

  const toggle = (pilot: string) => {
    const next = selected.includes(pilot)
      ? selected.filter((item) => item !== pilot)
      : [...selected, pilot];
    onChange(next);
  };

  return (
    <div className="space-y-2">
      <Label>{t("pilot_cases")}</Label>
      <div className="flex flex-wrap gap-2">
        {ML_PILOT_CASES.map((pilot) => (
          <button
            key={pilot}
            type="button"
            disabled={disabled}
            onClick={() => toggle(pilot)}
            className={cn(
              "rounded-full border px-3 py-1 text-xs capitalize transition-colors disabled:opacity-50",
              selected.includes(pilot)
                ? "border-primary bg-primary/10 text-primary"
                : "border-border text-muted-foreground hover:border-primary/40",
            )}
          >
            {pilot}
          </button>
        ))}
      </div>
    </div>
  );
}

function NumberField({
  id,
  label,
  value,
  disabled,
  min,
  onChange,
}: {
  id: string;
  label: string;
  value: number;
  disabled?: boolean;
  min?: number;
  onChange: (value: number) => void;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        type="number"
        min={min}
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </div>
  );
}

function BuildDatasetFields({
  values,
  disabled,
  onChange,
}: {
  values: BuildDatasetForm;
  disabled?: boolean;
  onChange: (values: BuildDatasetForm) => void;
}) {
  const t = useTranslations("ml");

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <PilotCasePicker
          selected={values.pilot_cases}
          disabled={disabled}
          onChange={(pilot_cases) => onChange({ ...values, pilot_cases: pilot_cases as BuildDatasetForm["pilot_cases"] })}
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="dataset-freq">{t("frequency")}</Label>
        <select
          id="dataset-freq"
          disabled={disabled}
          value={values.freq}
          onChange={(event) => onChange({ ...values, freq: event.target.value })}
          className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-50"
        >
          <option value="6h">6h</option>
          <option value="1h">1h</option>
          <option value="1d">1d</option>
        </select>
      </div>
      <label className="flex items-center gap-2 self-end text-sm">
        <input
          type="checkbox"
          disabled={disabled}
          checked={values.strict_quality}
          onChange={(event) => onChange({ ...values, strict_quality: event.target.checked })}
          className="size-4 rounded border-input"
        />
        {t("strict_quality")}
      </label>
    </div>
  );
}

function TrainLstmFields({
  values,
  disabled,
  onChange,
}: {
  values: TrainLstmForm;
  disabled?: boolean;
  onChange: (values: TrainLstmForm) => void;
}) {
  const t = useTranslations("ml");

  return (
    <div className="grid gap-4 sm:grid-cols-3">
      <NumberField
        id="lstm-lookback"
        label={t("lookback_steps")}
        value={values.lookback_steps}
        min={1}
        disabled={disabled}
        onChange={(lookback_steps) => onChange({ ...values, lookback_steps })}
      />
      <NumberField
        id="lstm-forecast"
        label={t("forecast_steps")}
        value={values.forecast_steps}
        min={1}
        disabled={disabled}
        onChange={(forecast_steps) => onChange({ ...values, forecast_steps })}
      />
      <NumberField
        id="lstm-epochs"
        label={t("max_epochs")}
        value={values.max_epochs}
        min={1}
        disabled={disabled}
        onChange={(max_epochs) => onChange({ ...values, max_epochs })}
      />
    </div>
  );
}

function TuneLstmFields({
  values,
  disabled,
  onChange,
}: {
  values: TuneLstmForm;
  disabled?: boolean;
  onChange: (values: TuneLstmForm) => void;
}) {
  const t = useTranslations("ml");

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <NumberField
        id="tune-epochs"
        label={t("tune_epochs")}
        value={values.tune_epochs}
        min={1}
        disabled={disabled}
        onChange={(tune_epochs) => onChange({ ...values, tune_epochs })}
      />
      <NumberField
        id="tune-patience"
        label={t("tune_patience")}
        value={values.tune_patience}
        min={1}
        disabled={disabled}
        onChange={(tune_patience) => onChange({ ...values, tune_patience })}
      />
    </div>
  );
}

function TrainRandomForestFields({
  values,
  disabled,
  onChange,
}: {
  values: TrainRandomForestForm;
  disabled?: boolean;
  onChange: (values: TrainRandomForestForm) => void;
}) {
  const t = useTranslations("ml");

  return (
    <div className="grid gap-4 sm:grid-cols-3">
      <NumberField
        id="rf-estimators"
        label={t("n_estimators")}
        value={values.n_estimators}
        min={1}
        disabled={disabled}
        onChange={(n_estimators) => onChange({ ...values, n_estimators })}
      />
      <NumberField
        id="rf-depth"
        label={t("max_depth")}
        value={values.max_depth}
        min={1}
        disabled={disabled}
        onChange={(max_depth) => onChange({ ...values, max_depth })}
      />
      <NumberField
        id="rf-seed"
        label={t("random_state")}
        value={values.random_state}
        disabled={disabled}
        onChange={(random_state) => onChange({ ...values, random_state })}
      />
    </div>
  );
}

function ScoreRandomForestFields({
  values,
  disabled,
  onChange,
}: {
  values: ScoreRandomForestForm;
  disabled?: boolean;
  onChange: (values: ScoreRandomForestForm) => void;
}) {
  const t = useTranslations("ml");

  return (
    <div className="space-y-1.5">
      <Label htmlFor="rf-split">{t("data_split")}</Label>
      <select
        id="rf-split"
        disabled={disabled}
        value={values.split}
        onChange={(event) =>
          onChange({ ...values, split: event.target.value as ScoreRandomForestForm["split"] })
        }
        className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-50"
      >
        <option value="test">{t("split_test")}</option>
        <option value="val">{t("split_val")}</option>
        <option value="train">{t("split_train")}</option>
      </select>
    </div>
  );
}

export function MlActionForm({ actionId, values, disabled, onChange }: MlActionFormProps) {
  if (!actionHasForm(actionId)) {
    return null;
  }

  if (actionId === "build-dataset") {
    return (
      <BuildDatasetFields
        values={values as BuildDatasetForm}
        disabled={disabled}
        onChange={onChange}
      />
    );
  }
  if (actionId === "train-lstm") {
    return (
      <TrainLstmFields
        values={values as TrainLstmForm}
        disabled={disabled}
        onChange={onChange}
      />
    );
  }
  if (actionId === "tune-lstm") {
    return (
      <TuneLstmFields
        values={values as TuneLstmForm}
        disabled={disabled}
        onChange={onChange}
      />
    );
  }
  if (actionId === "train-random-forest") {
    return (
      <TrainRandomForestFields
        values={values as TrainRandomForestForm}
        disabled={disabled}
        onChange={onChange}
      />
    );
  }
  if (actionId === "score-random-forest") {
    return (
      <ScoreRandomForestFields
        values={values as ScoreRandomForestForm}
        disabled={disabled}
        onChange={onChange}
      />
    );
  }

  return null;
}
