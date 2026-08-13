"use client";

import Link from "next/link";
import { CheckCircle2, CircleAlert, CircleDashed, ArrowRight } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { MlPipelineState, MlPipelineTab } from "@/lib/ml-pipeline";
import { cn } from "@/lib/utils";

const STEP_LABEL_KEYS: Record<MlPipelineTab, "tab_dataset" | "tab_lstm" | "tab_rf"> = {
  dataset: "tab_dataset",
  lstm: "tab_lstm",
  "random-forest": "tab_rf",
};

type MlPipelineGuideProps = {
  pipeline: MlPipelineState;
  onGoToTab: (tab: MlPipelineTab) => void;
  onRetryStatus: () => void;
  isRefreshingStatus: boolean;
};

export function MlPipelineGuide({
  pipeline,
  onGoToTab,
  onRetryStatus,
  isRefreshingStatus,
}: MlPipelineGuideProps) {
  const t = useTranslations("ml");

  return (
    <Card className="border-border/70">
      <CardHeader className="pb-3">
        <CardTitle className="text-base">{t("pipeline_title")}</CardTitle>
        <CardDescription>{t("pipeline_desc")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <ol className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-2 sm:gap-y-2">
          {pipeline.steps.map((step, index) => {
            const Icon = step.fetchFailed
              ? CircleAlert
              : step.ready
                ? CheckCircle2
                : CircleDashed;
            const iconClass = step.fetchFailed
              ? "text-amber-600 dark:text-amber-400"
              : step.ready
                ? "text-emerald-600 dark:text-emerald-400"
                : "text-muted-foreground";

            return (
              <li key={step.id} className="flex items-center gap-2">
                {index > 0 ? (
                  <ArrowRight
                    className="hidden size-3.5 shrink-0 text-muted-foreground sm:block"
                    aria-hidden
                  />
                ) : null}
                <span
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium",
                    step.ready
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300"
                      : step.fetchFailed
                        ? "border-amber-500/30 bg-amber-500/10 text-amber-900 dark:text-amber-300"
                        : "border-border bg-muted text-muted-foreground",
                  )}
                >
                  <Icon className={cn("size-3.5", iconClass)} aria-hidden />
                  {t(STEP_LABEL_KEYS[step.id])}
                </span>
              </li>
            );
          })}
        </ol>

        {pipeline.allReady ? (
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-muted-foreground">{t("pipeline_all_ready")}</p>
            <Link
              href="/scenarios"
              className={cn(buttonVariants({ size: "sm" }))}
            >
              {t("open_scenarios")}
            </Link>
          </div>
        ) : pipeline.nextNeedsRetry ? (
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-muted-foreground">{t("pipeline_retry_status")}</p>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={onRetryStatus}
              disabled={isRefreshingStatus}
            >
              {t("refresh_artifacts")}
            </Button>
          </div>
        ) : pipeline.nextTab ? (
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-muted-foreground">
              {t("pipeline_next", {
                step: t(STEP_LABEL_KEYS[pipeline.nextTab]),
              })}
            </p>
            <Button
              type="button"
              size="sm"
              onClick={() => onGoToTab(pipeline.nextTab!)}
            >
              {t("pipeline_go_to", {
                step: t(STEP_LABEL_KEYS[pipeline.nextTab]),
              })}
            </Button>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
