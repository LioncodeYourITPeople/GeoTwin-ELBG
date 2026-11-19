"use client";

import { useCallback, useState } from "react";
import { LoaderCircle, RefreshCw, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";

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
import {
  COLLECTED_DATA_CLEAR_PHRASE,
  clearCollectedData,
  fetchCollectedDataPreview,
  type CollectedDataPreview,
} from "@/lib/collected-data";

export function CollectedDataTool() {
  const t = useTranslations("tools");
  const tc = useTranslations("common");
  const [preview, setPreview] = useState<CollectedDataPreview | null>(null);
  const [phrase, setPhrase] = useState("");
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const loadPreview = useCallback(async () => {
    setLoadingPreview(true);
    setError(null);
    setSuccess(null);
    try {
      setPreview(await fetchCollectedDataPreview());
    } catch (err) {
      setPreview(null);
      setError(err instanceof Error ? err.message : t("clear_preview_error"));
    } finally {
      setLoadingPreview(false);
    }
  }, [t]);

  const handleClear = useCallback(async () => {
    if (!window.confirm(t("clear_confirm_dialog"))) {
      return;
    }
    setClearing(true);
    setError(null);
    setSuccess(null);
    try {
      const result = await clearCollectedData(phrase);
      setSuccess(
        t("clear_success", {
          rows: result.rows_deleted,
          tables: result.tables_truncated,
        }),
      );
      setPhrase("");
      await loadPreview();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("clear_error"));
    } finally {
      setClearing(false);
    }
  }, [loadPreview, phrase, t]);

  return (
    <Card className="border-destructive/40">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg text-destructive">
          <Trash2 className="size-5" aria-hidden />
          {t("clear_title")}
        </CardTitle>
        <CardDescription>{t("clear_description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <Button
          type="button"
          variant="outline"
          onClick={() => void loadPreview()}
          disabled={loadingPreview}
        >
          {loadingPreview ? (
            <LoaderCircle className="size-4 animate-spin" aria-hidden />
          ) : (
            <RefreshCw className="size-4" aria-hidden />
          )}
          {t("clear_preview")}
        </Button>

        {preview ? (
          <div className="space-y-3">
            <p className="text-sm font-medium">
              {t("clear_total_rows", { count: preview.total_rows })}
            </p>
            <div className="max-h-48 overflow-auto rounded-md border text-xs">
              <table className="w-full">
                <tbody>
                  {Object.entries(preview.table_counts)
                    .filter(([, count]) => count > 0)
                    .map(([table, count]) => (
                      <tr key={table} className="border-t">
                        <td className="px-2 py-1 font-mono">{table}</td>
                        <td className="px-2 py-1 tabular-nums text-right">{count}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
            {preview.local_artifact_actions.length ? (
              <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">
                {preview.local_artifact_actions.map((action) => (
                  <li key={action}>{action}</li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}

        <div className="space-y-2 border-t pt-4">
          <Label htmlFor="clear-phrase">{t("clear_phrase_label")}</Label>
          <Input
            id="clear-phrase"
            value={phrase}
            onChange={(event) => setPhrase(event.target.value)}
            placeholder={COLLECTED_DATA_CLEAR_PHRASE}
            autoComplete="off"
          />
          <p className="text-xs text-muted-foreground">
            {t("clear_phrase_hint", { phrase: COLLECTED_DATA_CLEAR_PHRASE })}
          </p>
          <Button
            type="button"
            variant="destructive"
            disabled={clearing || phrase.trim() !== COLLECTED_DATA_CLEAR_PHRASE}
            onClick={() => void handleClear()}
          >
            {clearing ? (
              <LoaderCircle className="size-4 animate-spin" aria-hidden />
            ) : (
              <Trash2 className="size-4" aria-hidden />
            )}
            {t("clear_submit")}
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
            <AlertDescription>{success}</AlertDescription>
          </Alert>
        ) : null}
      </CardContent>
    </Card>
  );
}