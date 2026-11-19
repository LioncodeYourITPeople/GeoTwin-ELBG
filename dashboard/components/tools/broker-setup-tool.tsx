"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { LoaderCircle, Satellite, Sprout } from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { HistorizationStatus } from "@/lib/ngsi-types";
import {
  enqueueFlowTest,
  fetchHistorizationStatus,
  registerGeotwinSubscriptions,
  seedDemoEntities,
} from "@/lib/operator-ngsi";
import { resolveQueuedResult } from "@/lib/job-tracker";

export function BrokerSetupTool() {
  const t = useTranslations("tools");
  const tc = useTranslations("common");
  const [historization, setHistorization] = useState<HistorizationStatus | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const refreshStatus = useCallback(async () => {
    try {
      setHistorization(await fetchHistorizationStatus());
    } catch {
      setHistorization(null);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refreshStatus();
  }, [refreshStatus]);

  const runAction = useCallback(
    async (id: string, action: () => Promise<unknown>) => {
      setBusy(id);
      setError(null);
      setSuccess(null);
      try {
        const result = await action();
        if (result && typeof result === "object" && "job_id" in result) {
          await resolveQueuedResult(result);
          setSuccess(t("broker_flow_test_done"));
        } else if (id === "seed") {
          const seeded = (result as { seeded?: number }).seeded ?? 0;
          setSuccess(t("broker_seed_done", { count: seeded }));
        } else if (id === "subscriptions") {
          const registered = (result as { registered?: number }).registered ?? 0;
          setSuccess(t("broker_subscriptions_done", { count: registered }));
        }
        await refreshStatus();
      } catch (err) {
        setError(err instanceof Error ? err.message : t("broker_action_error"));
      } finally {
        setBusy(null);
      }
    },
    [refreshStatus, t],
  );

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg">
          <Satellite className="size-5 text-primary" aria-hidden />
          {t("broker_title")}
        </CardTitle>
        <CardDescription>{t("broker_description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {historization ? (
          <div className="grid gap-2 rounded-md border border-border/70 bg-muted/30 p-3 text-sm sm:grid-cols-2">
            <p>
              <span className="text-muted-foreground">{t("broker_timescale")}: </span>
              {historization.timescale}
            </p>
            <p>
              <span className="text-muted-foreground">{t("broker_postgis")}: </span>
              {historization.postgis}
            </p>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">{t("broker_status_unavailable")}</p>
        )}

        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="secondary"
            disabled={busy !== null}
            onClick={() => void runAction("seed", seedDemoEntities)}
          >
            {busy === "seed" ? (
              <LoaderCircle className="size-4 animate-spin" aria-hidden />
            ) : (
              <Sprout className="size-4" aria-hidden />
            )}
            {t("broker_seed")}
          </Button>
          <Button
            type="button"
            variant="secondary"
            disabled={busy !== null}
            onClick={() => void runAction("subscriptions", registerGeotwinSubscriptions)}
          >
            {busy === "subscriptions" ? (
              <LoaderCircle className="size-4 animate-spin" aria-hidden />
            ) : null}
            {t("broker_subscriptions")}
          </Button>
          <Button
            type="button"
            disabled={busy !== null}
            onClick={() => void runAction("flow-test", enqueueFlowTest)}
          >
            {busy === "flow-test" ? (
              <LoaderCircle className="size-4 animate-spin" aria-hidden />
            ) : null}
            {t("broker_flow_test")}
          </Button>
        </div>

        {error ? (
          <Alert variant="destructive">
            <AlertTitle>{tc("error")}</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        {success ? (
          <Alert>
            <AlertTitle>{tc("success")}</AlertTitle>
            <AlertDescription className="flex flex-wrap items-center gap-2">
              {success}
              <Link href="/jobs" className={buttonVariants({ variant: "link", size: "sm" })}>
                {t("open_job_queue")}
              </Link>
            </AlertDescription>
          </Alert>
        ) : null}
      </CardContent>
    </Card>
  );
}