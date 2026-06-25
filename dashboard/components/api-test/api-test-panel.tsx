"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import {
  CircleX,
  FlaskConical,
  LoaderCircle,
  Play,
} from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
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

  const durationMs = Math.round(performance.now() - started);
  const contentType = response.headers.get("content-type");

  if (action.method === "HEAD" || response.status === 204) {
    return {
      status: response.status,
      statusText: response.statusText,
      durationMs,
      body: "",
      contentType,
    };
  }

  const raw = await response.text();
  return {
    status: response.status,
    statusText: response.statusText,
    durationMs,
    body: formatBody(raw, contentType),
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
      <span className="ml-auto font-mono text-[10px] uppercase text-muted-foreground">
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
                {!allowed ? ` · requires ${roleLabel(action.minRole)}` : null}
                {action.destructive ? " · destructive" : null}
                {action.slow ? " · may take a while" : null}
              </p>
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}

export function ApiTestPanel({ category, userRoles }: ApiTestPanelProps) {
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
        runError instanceof Error ? runError.message : "Request failed",
      );
    } finally {
      setRunningId(null);
    }
  }, []);

  const handleCustomRun = useCallback(async () => {
    const path = customPath.startsWith("/") ? customPath : `/${customPath}`;
    await handleRun({
      id: "custom",
      label: "Custom request",
      method: customMethod as ApiTestAction["method"],
      path,
      body: customBody || undefined,
      minRole: "authenticated",
    });
  }, [customBody, customMethod, customPath, handleRun]);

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
      <section className="space-y-2">
        <div className="flex items-center gap-2">
          <FlaskConical className="size-5 text-primary" />
          <h1 className="text-3xl font-semibold tracking-tight">
            {category.title}
          </h1>
        </div>
        <p className="max-w-3xl text-muted-foreground">{category.description}</p>
        <p className="text-sm text-muted-foreground">
          Your roles:{" "}
          {userRoles.length > 0 ? userRoles.join(", ") : "none detected"}
        </p>
      </section>

      {category.id === "ml" ? (
        <Card className="border-primary/20 bg-primary/5">
          <CardContent className="py-4 text-sm text-muted-foreground">
            For artifact status cards and grouped job tabs, use the dedicated{" "}
            <Link
              href="/ml"
              className="font-medium text-primary underline-offset-4 hover:underline"
            >
              ML jobs dashboard
            </Link>
            .
          </CardContent>
        </Card>
      ) : null}

      {error ? (
        <Alert variant="destructive">
          <CircleX className="size-4" />
          <AlertTitle>Request failed</AlertTitle>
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
              <CardTitle>Custom request</CardTitle>
              <CardDescription>
                Send any backend path through the authenticated proxy
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-[120px_minmax(0,1fr)]">
                <div className="space-y-1.5">
                  <Label htmlFor="custom-method">Method</Label>
                  <Input
                    id="custom-method"
                    value={customMethod}
                    onChange={(event) => setCustomMethod(event.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="custom-path">Path</Label>
                  <Input
                    id="custom-path"
                    value={customPath}
                    onChange={(event) => setCustomPath(event.target.value)}
                  />
                </div>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="custom-body">Body (optional)</Label>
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
                Send custom request
              </Button>
            </CardContent>
          </Card>
        </div>

        <Card className="border-border/70 xl:sticky xl:top-6 xl:self-start">
          <CardHeader>
            <CardTitle>Response</CardTitle>
            <CardDescription>
              {lastPath ? lastPath : "Run a preset or custom request"}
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
                  <p className="text-sm text-muted-foreground">Empty body</p>
                )}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                Responses appear here with status, timing, and formatted JSON
                when applicable.
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
