"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import {
  CircleX,
  FlaskConical,
  LoaderCircle,
  Play,
} from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/page-header";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type {
  ApiTestAction,
  ApiTestCategory,
  ApiTestResult,
  ApiTestSection,
} from "@/lib/api-test-types";
import { roleLabel, userHasMinRole } from "@/lib/api-test-roles";
import { HIGHLIGHT_CALLOUT, LINK_HIGHLIGHT } from "@/lib/theme-highlights";
import { cn } from "@/lib/utils";

type ApiTestPanelProps = {
  category: ApiTestCategory;
  userRoles: string[];
};

function formatBody(body: string, contentType: string | null): string {
  if (!body.trim()) {
    return body;
  }

  if (contentType?.includes("application/json")) {
    try {
      return JSON.stringify(JSON.parse(body), null, 2);
    } catch {
      return body;
    }
  }

  return body;
}

async function runAction(action: ApiTestAction): Promise<ApiTestResult> {
  const started = performance.now();
  const headers = new Headers();
  if (action.body !== undefined) {
    headers.set("Content-Type", action.contentType ?? "application/json");
  }

  const response = await fetch(`/api/backend${action.path}`, {
    method: action.method,
    headers,
    body: action.body,
    cache: "no-store",
  });

  const contentType = response.headers.get("content-type");

  if (action.method === "HEAD" || response.status === 204) {
    return {
      status: response.status,
      statusText: response.statusText,
      durationMs: Math.round(performance.now() - started),
      body: "",
      contentType,
    };
  }

  const raw = await response.text();
  let bodyOut = formatBody(raw, contentType);

  if (response.ok && action.method === "POST" && action.slow && raw) {
    const parsed = JSON.parse(raw) as unknown;
    const { resolveQueuedResult } = await import("@/lib/job-tracker");
    try {
      const resolved = await resolveQueuedResult(parsed);
      if (resolved.enqueued) {
        bodyOut = formatBody(JSON.stringify(resolved.result ?? {}), "application/json");
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      bodyOut = formatBody(
        JSON.stringify({ ok: false, error: message }, null, 2),
        "application/json",
      );
      return {
        status: 500,
        statusText: "Job Failed",
        durationMs: Math.round(performance.now() - started),
        body: bodyOut,
        contentType: "application/json",
      };
    }
  }

  return {
    status: response.status,
    statusText: response.statusText,
    durationMs: Math.round(performance.now() - started),
    body: bodyOut,
    contentType,
  };
}

function ActionButton({
  action,
  allowed,
  running,
  active,
  onRun,
}: {
  action: ApiTestAction;
  allowed: boolean;
  running: boolean;
  active: boolean;
  onRun: (action: ApiTestAction) => void;
}) {
  return (
    <Button
      type="button"
      variant={active ? "default" : "outline"}
      size="sm"
      disabled={!allowed || running}
      onClick={() => onRun(action)}
      className="justify-start"
    >
      {running && active ? (
        <LoaderCircle className="size-4 animate-spin" />
      ) : (
        <Play className="size-4" />
      )}
      <span className="truncate">{action.label}</span>
      <span className="ml-auto font-mono text-xs uppercase text-muted-foreground">
        {action.method}
      </span>
    </Button>
  );
}

function SectionCard({
  section,
  userRoles,
  runningId,
  onRun,
}: {
  section: ApiTestSection;
  userRoles: string[];
  runningId: string | null;
  onRun: (action: ApiTestAction) => void;
}) {
  const t = useTranslations("api_test");

  return (
    <Card className="border-border/70">
      <CardHeader>
        <CardTitle>{section.title}</CardTitle>
        {section.description ? (
          <CardDescription>{section.description}</CardDescription>
        ) : null}
      </CardHeader>
      <CardContent className="grid gap-2 sm:grid-cols-2">
        {section.actions.map((action) => {
          const allowed = userHasMinRole(userRoles, action.minRole);
          return (
            <div key={action.id} className="space-y-1">
              <ActionButton
                action={action}
                allowed={allowed}
                running={runningId !== null}
                active={runningId === action.id}
                onRun={onRun}
              />
              <p className="px-1 text-xs text-muted-foreground">
                {action.description ?? action.path}
                {!allowed ? t('requires_role', { role: roleLabel(action.minRole) }) : null}
                {action.destructive ? t('destructive') : null}
                {action.slow ? t('may_take_while') : null}
              </p>
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}

export function ApiTestPanel({ category, userRoles }: ApiTestPanelProps) {
  const t = useTranslations("api_test");

  const [runningId, setRunningId] = useState<string | null>(null);
  const [result, setResult] = useState<ApiTestResult | null>(null);
  const [lastPath, setLastPath] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [customMethod, setCustomMethod] = useState("GET");
  const [customPath, setCustomPath] = useState("/api/me");
  const [customBody, setCustomBody] = useState("");

  const handleRun = useCallback(async (action: ApiTestAction) => {
    setRunningId(action.id);
    setError(null);
    setLastPath(action.path);

    try {
      const payload = await runAction(action);
      setResult(payload);
    } catch (runError) {
      setResult(null);
      setError(
        runError instanceof Error ? runError.message : t('request_failed'),
      );
    } finally {
      setRunningId(null);
    }
  }, [t]);

  const handleCustomRun = useCallback(async () => {
    const path = customPath.startsWith("/") ? customPath : `/${customPath}`;
    await handleRun({
      id: "custom",
      label: t('custom_request'),
      method: customMethod as ApiTestAction["method"],
      path,
      body: customBody || undefined,
      minRole: "authenticated",
    });
  }, [customBody, customMethod, customPath, handleRun, t]);

  const statusClass = useMemo(() => {
    if (!result) {
      return "";
    }
    if (result.status >= 200 && result.status < 300) {
      return "text-emerald-600 dark:text-emerald-400";
    }
    if (result.status >= 400) {
      return "text-destructive";
    }
    return "text-muted-foreground";
  }, [result]);

  return (
    <div className="space-y-6">
      <PageHeader
        icon={FlaskConical}
        title={category.title}
        description={category.description}
        meta={t('your_roles', { roles: userRoles.length > 0 ? userRoles.join(", ") : t('none_detected') })}
      />

      {category.id === "ml" ? (
        <Card className={HIGHLIGHT_CALLOUT}>
          <CardContent className="py-4 text-sm text-muted-foreground">
            {t.rich('ml_dashboard_hint', {
              link: (chunks) => <Link href="/ml" className={LINK_HIGHLIGHT}>{chunks}</Link>,
            })}
          </CardContent>
        </Card>
      ) : null}

      {error ? (
        <Alert variant="destructive">
          <CircleX className="size-4" />
          <AlertTitle>{t('request_failed')}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="space-y-4">
          {category.sections.map((section) => (
            <SectionCard
              key={section.id}
              section={section}
              userRoles={userRoles}
              runningId={runningId}
              onRun={(action) => void handleRun(action)}
            />
          ))}

          <Card className="border-border/70">
            <CardHeader>
              <CardTitle>{t('custom_request')}</CardTitle>
              <CardDescription>{t('custom_request_desc')}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-[120px_minmax(0,1fr)]">
                <div className="space-y-1.5">
                  <Label htmlFor="custom-method">{t('method')}</Label>
                  <Input
                    id="custom-method"
                    value={customMethod}
                    onChange={(event) => setCustomMethod(event.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="custom-path">{t('path')}</Label>
                  <Input
                    id="custom-path"
                    value={customPath}
                    onChange={(event) => setCustomPath(event.target.value)}
                  />
                </div>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="custom-body">{t('body_optional')}</Label>
                <textarea
                  id="custom-body"
                  value={customBody}
                  onChange={(event) => setCustomBody(event.target.value)}
                  rows={6}
                  className="w-full rounded-lg border border-input bg-transparent px-2.5 py-2 font-mono text-xs outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
                />
              </div>
              <Button
                type="button"
                onClick={() => void handleCustomRun()}
                disabled={runningId !== null}
              >
                {runningId === "custom" ? (
                  <LoaderCircle className="size-4 animate-spin" />
                ) : (
                  <Play className="size-4" />
                )}
                {t('send_custom_request')}
              </Button>
            </CardContent>
          </Card>
        </div>

        <Card className="border-border/70 xl:sticky xl:top-6 xl:self-start">
          <CardHeader>
            <CardTitle>{t('response')}</CardTitle>
            <CardDescription>
              {lastPath ? lastPath : t('run_prompt')}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {result ? (
              <>
                <div className="flex flex-wrap items-center gap-3 text-sm">
                  <span className={cn("font-medium", statusClass)}>
                    {result.status} {result.statusText}
                  </span>
                  <span className="text-muted-foreground">
                    {result.durationMs} ms
                  </span>
                  {result.contentType ? (
                    <span className="truncate font-mono text-xs text-muted-foreground">
                      {result.contentType}
                    </span>
                  ) : null}
                </div>
                {result.body ? (
                  <pre className="max-h-[70vh] overflow-auto rounded-lg bg-muted/40 p-3 font-mono text-xs leading-relaxed">
                    {result.body}
                  </pre>
                ) : (
                  <p className="text-sm text-muted-foreground">{t('empty_body')}</p>
                )}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                {t('response_placeholder')}
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
