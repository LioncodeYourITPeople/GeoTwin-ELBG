"use client";

import { useCallback, useState } from "react";
import { LoaderCircle } from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  approveSchema,
  fetchDataModellerCatalog,
  previewSchemaSamples,
  type DataModellerCatalogItem,
  type DataModellerCatalogResponse,
} from "@/lib/data-modeller";
import { userHasMinRole } from "@/lib/api-test-roles";
import { userIsAdmin } from "@/lib/roles";
import { seedSyntheticFromDataModeller } from "@/lib/operator-ngsi";
import { cn } from "@/lib/utils";

type Props = {
  initialCatalog: DataModellerCatalogResponse;
  userRoles: string[];
  nestosUrl: string | null;
  sandanskiUrl: string | null;
};

const DEFAULT_RECORDS = 2;

export function StewardPanel({
  initialCatalog,
  userRoles,
  nestosUrl,
  sandanskiUrl,
}: Props) {
  const t = useTranslations("dataModeller");
  const tc = useTranslations("common");
  const [catalog, setCatalog] = useState(initialCatalog);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [previewRef, setPreviewRef] = useState<string | null>(null);
  const [previewJson, setPreviewJson] = useState<string | null>(null);
  const [approveRef, setApproveRef] = useState<string | null>(null);
  const [evaluationScore, setEvaluationScore] = useState("100");

  const isAdmin = userIsAdmin(userRoles);
  const isOperator = userHasMinRole(userRoles, "operator");

  const refreshCatalog = useCallback(async () => {
    try {
      setCatalog(await fetchDataModellerCatalog());
    } catch {
      /* keep last catalog */
    }
  }, []);

  const run = useCallback(
    async (key: string, action: () => Promise<void>) => {
      setBusy(key);
      setError(null);
      setSuccess(null);
      try {
        await action();
        await refreshCatalog();
      } catch (err) {
        setError(err instanceof Error ? err.message : t("actionError"));
      } finally {
        setBusy(null);
      }
    },
    [refreshCatalog, t],
  );

  const onPreview = (item: DataModellerCatalogItem) => {
    void run(`preview-${item.reference_name}`, async () => {
      const result = await previewSchemaSamples(item.reference_name, 3);
      setPreviewRef(item.reference_name);
      setPreviewJson(JSON.stringify(result.synthetic_data, null, 2));
    });
  };

  const onLoadScorpio = (item: DataModellerCatalogItem) => {
    void run(`load-${item.reference_name}`, async () => {
      const result = await seedSyntheticFromDataModeller({
        reference_names: [item.reference_name],
        records_per_schema: DEFAULT_RECORDS,
      });
      setSuccess(t("loadScorpioDone", { count: result.seeded, name: item.name }));
    });
  };

  const onApprove = (item: DataModellerCatalogItem) => {
    const score = Number.parseInt(evaluationScore, 10);
    if (Number.isNaN(score) || score < 80 || score > 100) {
      setError(t("approveScoreInvalid"));
      return;
    }
    void run(`approve-${item.reference_name}`, async () => {
      await approveSchema(item.reference_name, score);
      setApproveRef(null);
      setSuccess(t("approveDone", { name: item.name }));
    });
  };

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">{t("stewardTitle")}</CardTitle>
          <CardDescription>{t("stewardDescription")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!catalog.reachable ? (
            <p className="text-sm text-muted-foreground">{t("syncApiUnreachable")}</p>
          ) : null}

          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          {success ? (
            <Alert>
              <AlertDescription>{success}</AlertDescription>
            </Alert>
          ) : null}

          <SchemaCatalogTable
            items={catalog.items}
            busy={busy}
            isAdmin={isAdmin}
            isOperator={isOperator}
            onPreview={onPreview}
            onLoadScorpio={onLoadScorpio}
            onOpenApprove={(ref) => {
              setApproveRef(ref);
              setEvaluationScore("100");
              setError(null);
            }}
            t={t}
          />

          {previewJson && previewRef ? (
            <Card className="border-dashed">
              <CardHeader className="pb-2">
                <CardTitle className="text-base">
                  {t("previewTitle", { ref: previewRef })}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <pre className="max-h-64 overflow-auto rounded-md bg-muted/50 p-3 text-xs">
                  {previewJson}
                </pre>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="mt-2"
                  onClick={() => {
                    setPreviewJson(null);
                    setPreviewRef(null);
                  }}
                >
                  {tc("close")}
                </Button>
              </CardContent>
            </Card>
          ) : null}

          {approveRef && isAdmin ? (
            <Card className="border-dashed">
              <CardHeader className="pb-2">
                <CardTitle className="text-base">{t("approveTitle")}</CardTitle>
                <CardDescription>{t("approveHint")}</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-end">
                <div className="space-y-1">
                  <Label htmlFor="dm-eval-score">{t("approveScoreLabel")}</Label>
                  <Input
                    id="dm-eval-score"
                    type="number"
                    min={80}
                    max={100}
                    value={evaluationScore}
                    onChange={(e) => setEvaluationScore(e.target.value)}
                    className="w-28"
                  />
                </div>
                <div className="flex gap-2">
                  <Button
                    type="button"
                    disabled={busy !== null}
                    onClick={() => {
                      const item = catalog.items.find((i) => i.reference_name === approveRef);
                      if (item) {
                        onApprove(item);
                      }
                    }}
                  >
                    {busy?.startsWith("approve-") ? (
                      <LoaderCircle className="size-4 animate-spin" aria-hidden />
                    ) : null}
                    {t("approveConfirm")}
                  </Button>
                  <Button type="button" variant="outline" onClick={() => setApproveRef(null)}>
                    {tc("cancel")}
                  </Button>
                </div>
              </CardContent>
            </Card>
          ) : null}

          {(nestosUrl || sandanskiUrl) && (
            <div className="flex flex-wrap gap-2 border-t border-border/70 pt-4">
              <span className="w-full text-sm text-muted-foreground">{t("advancedTool9")}</span>
              {nestosUrl ? (
                <a href={nestosUrl} target="_blank" rel="noreferrer" className={buttonVariants()}>
                  {t("signInNestos")}
                </a>
              ) : null}
              {sandanskiUrl ? (
                <a
                  href={sandanskiUrl}
                  target="_blank"
                  rel="noreferrer"
                  className={cn(buttonVariants({ variant: "outline" }))}
                >
                  {t("signInSandanski")}
                </a>
              ) : null}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function SchemaCatalogTable({
  items,
  busy,
  isAdmin,
  isOperator,
  onPreview,
  onLoadScorpio,
  onOpenApprove,
  t,
}: {
  items: DataModellerCatalogItem[];
  busy: string | null;
  isAdmin: boolean;
  isOperator: boolean;
  onPreview: (item: DataModellerCatalogItem) => void;
  onLoadScorpio: (item: DataModellerCatalogItem) => void;
  onOpenApprove: (ref: string) => void;
  t: ReturnType<typeof useTranslations>;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[36rem] border-collapse text-sm">
        <thead>
          <tr className="border-b text-left text-muted-foreground">
            <th className="py-2 pr-3 font-medium">{t("columnModel")}</th>
            <th className="py-2 pr-3 font-medium">{t("columnApproved")}</th>
            <th className="py-2 pr-3 font-medium">{t("columnSync")}</th>
            <th className="py-2 font-medium">{t("columnActions")}</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.reference_name} className="border-b border-border/60 align-top">
              <td className="py-3 pr-3">
                <p className="font-medium">{item.name}</p>
                <p className="font-mono text-xs text-muted-foreground">{item.reference_name}</p>
              </td>
              <td className="py-3 pr-3">
                {item.is_approved === null
                  ? "—"
                  : item.is_approved
                    ? t("approvalYes")
                    : t("approvalNo")}
              </td>
              <td className="py-3 pr-3">
                <span>{t(`syncStatus_${item.sync_status}`)}</span>
                {item.sync_detail ? (
                  <p className="text-xs text-muted-foreground">{item.sync_detail}</p>
                ) : null}
              </td>
              <td className="py-3">
                <div className="flex flex-wrap gap-2">
                  {isOperator && item.schema_id ? (
                    <>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={busy !== null}
                        onClick={() => onPreview(item)}
                      >
                        {busy === `preview-${item.reference_name}` ? (
                          <LoaderCircle className="size-4 animate-spin" aria-hidden />
                        ) : null}
                        {t("actionPreview")}
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        disabled={busy !== null}
                        onClick={() => onLoadScorpio(item)}
                      >
                        {busy === `load-${item.reference_name}` ? (
                          <LoaderCircle className="size-4 animate-spin" aria-hidden />
                        ) : null}
                        {t("actionLoadScorpio")}
                      </Button>
                    </>
                  ) : null}
                  {isAdmin && item.schema_id && !item.is_approved ? (
                    <Button
                      type="button"
                      size="sm"
                      disabled={busy !== null}
                      onClick={() => onOpenApprove(item.reference_name)}
                    >
                      {t("actionApprove")}
                    </Button>
                  ) : null}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}