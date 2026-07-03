"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { ChevronDown, ChevronUp, History, LoaderCircle, Play, Plus, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { InterventionType, ScenarioRun, ScenarioRunDetail } from "@/lib/scenario-types";
import {
  ALL_FORECAST_HORIZONS,
  DEFAULT_HISTORY_DAYS,
  DEFAULT_INTERVENTION,
  DEFAULT_SCENARIO_DESCRIPTION,
  DEFAULT_SCENARIO_NAME,
  PILOT_CASES,
  SCENARIO_TEMPLATES,
  buildScenarioRunRequest,
  defaultParamValues,
  fetchRunDetail,
  loadScenarioDraft,
  paramsFromObject,
  saveScenarioDraft,
  validateInterventionParams,
  type ScenarioFormDraft,
  type ScenarioReadiness,
} from "@/lib/scenarios";

type InterventionDraft = ScenarioFormDraft["interventions"][number];

type ScenarioDefinitionFormProps = {
  interventionTypes: InterventionType[];
  isAdmin: boolean;
  runs: ScenarioRun[];
  readiness: ScenarioReadiness | null;
  isRunning: boolean;
  runElapsedSeconds: number;
  onRun: (request: ReturnType<typeof buildScenarioRunRequest>) => void;
  validationError: string | null;
  onClearValidationError: () => void;
};

function createDraft(
  interventionTypes: InterventionType[],
  type: string,
): InterventionDraft {
  const meta = interventionTypes.find((item) => item.type === type);
  return {
    type,
    allPilots: true,
    pilot_cases: [...PILOT_CASES],
    params: meta ? defaultParamValues(meta.params) : {},
  };
}

function initialDraft(
  interventionTypes: InterventionType[],
  defaultType: string,
): ScenarioFormDraft {
  const saved = loadScenarioDraft();
  if (saved) {
    return saved;
  }
  return {
    scenarioName: DEFAULT_SCENARIO_NAME,
    scenarioDescription: DEFAULT_SCENARIO_DESCRIPTION,
    selectedPilots: [...PILOT_CASES],
    forecastHorizons: [48, 72],
    historyDays: DEFAULT_HISTORY_DAYS,
    interventions: [createDraft(interventionTypes, defaultType)],
  };
}

function ListParamInput({
  value,
  onChange,
  placeholder,
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}) {
  const selected = value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
  const options = ["primary", "motorway", "trunk", "secondary"];

  const toggle = (option: string) => {
    const next = selected.includes(option)
      ? selected.filter((item) => item !== option)
      : [...selected, option];
    onChange(next.join(", "));
  };

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-2">
        {options.map((option) => (
          <button
            key={option}
            type="button"
            onClick={() => toggle(option)}
            className={`rounded-full border px-2.5 py-1 text-xs transition-colors ${
              selected.includes(option)
                ? "border-primary bg-primary/10 text-primary"
                : "border-border text-muted-foreground hover:border-primary/40"
            }`}
          >
            {option}
          </button>
        ))}
      </div>
      <Input value={value} placeholder={placeholder} onChange={(event) => onChange(event.target.value)} />
    </div>
  );
}

function FloatParamInput({
  value,
  onChange,
  min,
  max,
  description,
}: {
  value: string;
  onChange: (value: string) => void;
  min?: number;
  max?: number;
  description?: string;
}) {
  const numeric = Number.parseFloat(value);
  const sliderValue = Number.isNaN(numeric)
    ? min ?? 0
    : Math.min(max ?? 100, Math.max(min ?? 0, numeric));

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-3">
        <input
          type="range"
          min={min ?? 0}
          max={max ?? 100}
          step={1}
          value={sliderValue}
          onChange={(event) => onChange(event.target.value)}
          className="h-2 flex-1 accent-primary"
        />
        <Input
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="w-24 font-mono text-xs"
        />
      </div>
      {description ? <p className="text-xs text-muted-foreground">{description}</p> : null}
    </div>
  );
}

export function ScenarioDefinitionForm({
  interventionTypes,
  isAdmin,
  runs,
  readiness,
  isRunning,
  runElapsedSeconds,
  onRun,
  validationError,
  onClearValidationError,
}: ScenarioDefinitionFormProps) {
  const t = useTranslations("scenarios");
  const visibleTypes = useMemo(
    () =>
      interventionTypes.filter(
        (item) => isAdmin || item.type !== "column_scale",
      ),
    [interventionTypes, isAdmin],
  );
  const defaultType = visibleTypes[0]?.type ?? DEFAULT_INTERVENTION.type;

  const [draft, setDraft] = useState<ScenarioFormDraft>(() =>
    initialDraft(visibleTypes, defaultType),
  );
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [localErrors, setLocalErrors] = useState<string[]>([]);
  const [loadRunId, setLoadRunId] = useState("");

  const interventionByType = useMemo(() => {
    const map = new Map<string, InterventionType>();
    for (const item of visibleTypes) {
      map.set(item.type, item);
    }
    return map;
  }, [visibleTypes]);

  useEffect(() => {
    saveScenarioDraft(draft);
  }, [draft]);

  const updateDraft = useCallback((patch: Partial<ScenarioFormDraft>) => {
    onClearValidationError();
    setDraft((current) => ({ ...current, ...patch }));
  }, [onClearValidationError]);

  const applyTemplate = (templateId: string) => {
    const template = SCENARIO_TEMPLATES.find((item) => item.id === templateId);
    if (!template) {
      return;
    }
    updateDraft({
      scenarioName: template.name,
      scenarioDescription: template.scenarioDescription,
      interventions: template.interventions.map((item) => ({
        type: item.type,
        allPilots: item.pilot_cases === null,
        pilot_cases: item.pilot_cases ? [...item.pilot_cases] : [...PILOT_CASES],
        params: paramsFromObject(
          interventionByType.get(item.type)?.params ?? {},
          item.params,
        ),
      })),
    });
  };

  const loadFromHistory = async () => {
    if (!loadRunId) {
      return;
    }
    try {
      const detail: ScenarioRunDetail = await fetchRunDetail(loadRunId);
      const definition = detail.scenario_definition as {
        name?: string;
        description?: string;
        interventions?: Array<{
          type: string;
          pilot_cases?: string[] | null;
          params?: Record<string, unknown>;
        }>;
      };
      updateDraft({
        scenarioName: definition.name ?? detail.scenario_name,
        scenarioDescription: definition.description ?? "",
        interventions:
          definition.interventions?.map((item) => ({
            type: item.type,
            allPilots: !item.pilot_cases || item.pilot_cases.length === 0,
            pilot_cases: item.pilot_cases?.length ? [...item.pilot_cases] : [...PILOT_CASES],
            params: paramsFromObject(
              interventionByType.get(item.type)?.params ?? {},
              item.params ?? {},
            ),
          })) ?? draft.interventions,
      });
    } catch (error) {
      setLocalErrors([
        error instanceof Error ? error.message : "Failed to load scenario from history",
      ]);
    }
  };

  const handleSubmit = () => {
    const errors: string[] = [];
    if (!draft.scenarioName.trim()) {
      errors.push("Scenario name is required.");
    }
    if (draft.selectedPilots.length === 0) {
      errors.push("Select at least one pilot case.");
    }
    if (draft.forecastHorizons.length === 0) {
      errors.push("Select at least one forecast horizon.");
    }
    if (draft.interventions.length === 0) {
      errors.push("Add at least one intervention.");
    }
    for (const item of draft.interventions) {
      const meta = interventionByType.get(item.type);
      if (meta) {
        errors.push(
          ...validateInterventionParams(meta.params, item.params).map(
            (message) => `${item.type}: ${message}`,
          ),
        );
      }
    }
    setLocalErrors(errors);
    if (errors.length > 0) {
      return;
    }
    onRun(buildScenarioRunRequest(draft, interventionByType));
  };

  const modelsReady = readiness?.ready ?? true;

  return (
    <div className="space-y-4">
      {readiness && !modelsReady ? (
        <Alert variant="destructive">
          <AlertTitle>{t('models_not_ready')}</AlertTitle>
          <AlertDescription>
            {readiness.message ??
              t('models_not_ready_desc')}
          </AlertDescription>
        </Alert>
      ) : null}

      {(validationError || localErrors.length > 0) ? (
        <Alert variant="destructive">
          <AlertTitle>{t('cannot_run')}</AlertTitle>
          <AlertDescription>
            {validationError ?? localErrors.join(" ")}
          </AlertDescription>
        </Alert>
      ) : null}

      <div className="flex flex-wrap gap-2">
        {SCENARIO_TEMPLATES.map((template) => (
          <Button
            key={template.id}
            type="button"
            variant="outline"
            size="sm"
            onClick={() => applyTemplate(template.id)}
          >
            {template.label}
          </Button>
        ))}
      </div>

      <div className="grid gap-3 rounded-lg border border-border/70 bg-muted/20 p-3 md:grid-cols-[1fr_auto]">
        <div className="space-y-2">
          <Label htmlFor="load-run">{t('load_history')}</Label>
          <select
            id="load-run"
            className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
            value={loadRunId}
            onChange={(event) => setLoadRunId(event.target.value)}
          >
            <option value="">{t('select_previous')}</option>
            {runs.map((run) => (
              <option key={run.run_id} value={run.run_id}>
                {run.scenario_name} ({run.run_id.slice(0, 8)})
              </option>
            ))}
          </select>
        </div>
        <div className="flex items-end">
          <Button type="button" variant="secondary" onClick={() => void loadFromHistory()} disabled={!loadRunId}>
            <History className="size-4" />
            {t('load')}
          </Button>
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="scenario-name">{t('name')}</Label>
        <Input
          id="scenario-name"
          value={draft.scenarioName}
          onChange={(event) => updateDraft({ scenarioName: event.target.value })}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="scenario-description">{t('description')}</Label>
        <textarea
          id="scenario-description"
          className="min-h-20 w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
          value={draft.scenarioDescription}
          onChange={(event) => updateDraft({ scenarioDescription: event.target.value })}
        />
      </div>

      <div className="space-y-2">
        <Label>{t('pilot_cases')}</Label>
        <div className="flex flex-wrap gap-3">
          {PILOT_CASES.map((pilot) => (
            <label key={pilot} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={draft.selectedPilots.includes(pilot)}
                onChange={(event) => {
                  updateDraft({
                    selectedPilots: event.target.checked
                      ? [...draft.selectedPilots, pilot]
                      : draft.selectedPilots.filter((item) => item !== pilot),
                  });
                }}
              />
              {pilot}
            </label>
          ))}
        </div>
      </div>

      <button
        type="button"
        className="flex w-full items-center justify-between rounded-md border border-border/70 px-3 py-2 text-sm font-medium"
        onClick={() => setShowAdvanced((value) => !value)}
      >
        {t('advanced')}
        {showAdvanced ? <ChevronUp className="size-4" /> : <ChevronDown className="size-4" />}
      </button>

      {showAdvanced ? (
        <div className="space-y-4 rounded-lg border border-border/70 bg-muted/10 p-3">
          <div className="space-y-2">
            <Label>{t('forecast_horizons')}</Label>
            <div className="flex flex-wrap gap-3">
              {ALL_FORECAST_HORIZONS.map((horizon) => (
                <label key={horizon} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={draft.forecastHorizons.includes(horizon)}
                    onChange={(event) => {
                      updateDraft({
                        forecastHorizons: event.target.checked
                          ? [...draft.forecastHorizons, horizon].sort((a, b) => a - b)
                          : draft.forecastHorizons.filter((item) => item !== horizon),
                      });
                    }}
                  />
                  {horizon}h
                </label>
              ))}
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor="history-days">{t('history_window')}</Label>
            <Input
              id="history-days"
              type="number"
              min={7}
              max={365}
              value={draft.historyDays}
              onChange={(event) =>
                updateDraft({
                  historyDays: Number.parseInt(event.target.value, 10) || DEFAULT_HISTORY_DAYS,
                })
              }
            />
          </div>
        </div>
      ) : null}

      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <Label>{t('interventions')}</Label>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() =>
              updateDraft({
                interventions: [
                  ...draft.interventions,
                  createDraft(visibleTypes, defaultType),
                ],
              })
            }
          >
            <Plus className="size-4" />
            {t('add')}
          </Button>
        </div>

        {draft.interventions.map((item, index) => {
          const meta = interventionByType.get(item.type);
          return (
            <div
              key={`${item.type}-${index}`}
              className="space-y-3 rounded-lg border border-border/70 bg-muted/20 p-3"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex-1 space-y-2">
                  <Label>{t('type')}</Label>
                  <select
                    className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
                    value={item.type}
                    onChange={(event) => {
                      const nextType = event.target.value;
                      const nextMeta = interventionByType.get(nextType);
                      const interventions = draft.interventions.map((draftItem, draftIndex) =>
                        draftIndex === index
                          ? {
                              ...draftItem,
                              type: nextType,
                              params: nextMeta
                                ? defaultParamValues(nextMeta.params)
                                : {},
                            }
                          : draftItem,
                      );
                      updateDraft({ interventions });
                    }}
                  >
                    {visibleTypes.map((typeItem) => (
                      <option key={typeItem.type} value={typeItem.type}>
                        {typeItem.label}
                      </option>
                    ))}
                  </select>
                  {meta ? (
                    <p className="text-xs text-muted-foreground">{meta.description}</p>
                  ) : null}
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  disabled={draft.interventions.length === 1}
                  onClick={() =>
                    updateDraft({
                      interventions: draft.interventions.filter((_, draftIndex) => draftIndex !== index),
                    })
                  }
                >
                  <Trash2 className="size-4" />
                </Button>
              </div>

              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={item.allPilots}
                  onChange={(event) => {
                    const interventions = draft.interventions.map((draftItem, draftIndex) =>
                      draftIndex === index
                        ? { ...draftItem, allPilots: event.target.checked }
                        : draftItem,
                    );
                    updateDraft({ interventions });
                  }}
                />
                {t('apply_all')}
              </label>

              {!item.allPilots ? (
                <div className="flex flex-wrap gap-3">
                  {PILOT_CASES.map((pilot) => (
                    <label key={pilot} className="flex items-center gap-2 text-sm">
                      <input
                        type="checkbox"
                        checked={item.pilot_cases.includes(pilot)}
                        onChange={(event) => {
                          const interventions = draft.interventions.map((draftItem, draftIndex) => {
                            if (draftIndex !== index) {
                              return draftItem;
                            }
                            const pilots = event.target.checked
                              ? [...draftItem.pilot_cases, pilot]
                              : draftItem.pilot_cases.filter((value) => value !== pilot);
                            return { ...draftItem, pilot_cases: pilots };
                          });
                          updateDraft({ interventions });
                        }}
                      />
                      {pilot}
                    </label>
                  ))}
                </div>
              ) : null}

              {meta
                ? Object.entries(meta.params).map(([paramKey, schema]) => (
                    <div key={paramKey} className="space-y-1">
                      <Label>
                        {paramKey}
                        {schema.required ? " *" : ""}
                      </Label>
                      {schema.type === "float" ? (
                        <FloatParamInput
                          value={item.params[paramKey] ?? ""}
                          min={schema.min}
                          max={schema.max}
                          description={schema.description}
                          onChange={(value) => {
                            const interventions = draft.interventions.map((draftItem, draftIndex) =>
                              draftIndex === index
                                ? {
                                    ...draftItem,
                                    params: { ...draftItem.params, [paramKey]: value },
                                  }
                                : draftItem,
                            );
                            updateDraft({ interventions });
                          }}
                        />
                      ) : schema.type === "list[str]" ? (
                        <ListParamInput
                          value={item.params[paramKey] ?? ""}
                          placeholder={schema.description}
                          onChange={(value) => {
                            const interventions = draft.interventions.map((draftItem, draftIndex) =>
                              draftIndex === index
                                ? {
                                    ...draftItem,
                                    params: { ...draftItem.params, [paramKey]: value },
                                  }
                                : draftItem,
                            );
                            updateDraft({ interventions });
                          }}
                        />
                      ) : (
                        <Input
                          value={item.params[paramKey] ?? ""}
                          placeholder={schema.description}
                          onChange={(event) => {
                            const interventions = draft.interventions.map((draftItem, draftIndex) =>
                              draftIndex === index
                                ? {
                                    ...draftItem,
                                    params: {
                                      ...draftItem.params,
                                      [paramKey]: event.target.value,
                                    },
                                  }
                                : draftItem,
                            );
                            updateDraft({ interventions });
                          }}
                        />
                      )}
                    </div>
                  ))
                : null}
            </div>
          );
        })}
      </div>

      <Button
        type="button"
        onClick={handleSubmit}
        disabled={isRunning || !modelsReady}
      >
        {isRunning ? (
          <LoaderCircle className="size-4 animate-spin" />
        ) : (
          <Play className="size-4" />
        )}
        {isRunning ? t('running', { seconds: runElapsedSeconds }) : t('run_simulation')}
      </Button>
    </div>
  );
}
