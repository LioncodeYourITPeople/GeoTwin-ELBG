"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import {
  Building2,
  Download,
  FileUp,
  LoaderCircle,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
} from "lucide-react";

import { PoiPickerMap } from "@/components/facilities/poi-picker-map";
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  FACILITY_TYPES,
  createMunicipalPoi,
  deleteMunicipalPoi,
  downloadMunicipalPoisCsv,
  fetchMunicipalPois,
  importMunicipalPoisCsv,
  MUNICIPAL_POI_CSV_TEMPLATE,
  updateMunicipalPoi,
  type MunicipalPoi,
  type MunicipalPoiImportResponse,
} from "@/lib/municipal-pois";
import { municipalityLabel, normalizePilotRealm } from "@/lib/pilots";
import { homePilotFromUser } from "@/lib/sharing-types";
import { LINK_HIGHLIGHT } from "@/lib/theme-highlights";
import type { AuthUser } from "@/lib/session";

type MunicipalPoiPanelProps = {
  initialItems: MunicipalPoi[];
  user: AuthUser;
};

type FormMode = "closed" | "create" | "edit";

function formatCoord(value: number | null): string {
  if (value == null || Number.isNaN(value)) {
    return "—";
  }
  return value.toFixed(5);
}

export function MunicipalPoiPanel({ initialItems, user }: MunicipalPoiPanelProps) {
  const t = useTranslations("facilities");
  const tc = useTranslations("common");
  const homePilot = homePilotFromUser(user);

  const [items, setItems] = useState(initialItems);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<FormMode>("closed");
  const [editing, setEditing] = useState<MunicipalPoi | null>(null);

  const [name, setName] = useState("");
  const [facilityType, setFacilityType] = useState<string>(FACILITY_TYPES[0]);
  const [longitude, setLongitude] = useState<number | null>(null);
  const [latitude, setLatitude] = useState<number | null>(null);
  const [importing, setImporting] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [importResult, setImportResult] = useState<MunicipalPoiImportResponse | null>(null);

  const mapPilot =
    mode === "edit" && editing?.pilot_case
      ? normalizePilotRealm(editing.pilot_case)
      : homePilot;

  const existingForMap = useMemo(() => {
    if (mode === "edit" && editing) {
      return items.filter((row) => row.entity_id !== editing.entity_id);
    }
    return items;
  }, [items, mode, editing]);

  const mergePoi = useCallback((poi: MunicipalPoi) => {
    setItems((current) => {
      const next = [...current.filter((row) => row.entity_id !== poi.entity_id), poi];
      next.sort((a, b) =>
        `${a.pilot_case ?? ""}:${a.name}`.localeCompare(`${b.pilot_case ?? ""}:${b.name}`),
      );
      return next;
    });
  }, []);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const next = await fetchMunicipalPois();
      setItems((current) => {
        const byId = new Map(current.map((row) => [row.entity_id, row]));
        for (const row of next) {
          byId.set(row.entity_id, row);
        }
        return Array.from(byId.values()).sort((a, b) =>
          `${a.pilot_case ?? ""}:${a.name}`.localeCompare(`${b.pilot_case ?? ""}:${b.name}`),
        );
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : t("load_failed"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  const resetForm = useCallback(() => {
    setMode("closed");
    setEditing(null);
    setName("");
    setFacilityType(FACILITY_TYPES[0]);
    setLongitude(null);
    setLatitude(null);
    setError(null);
  }, []);

  const openCreate = useCallback(() => {
    setMode("create");
    setEditing(null);
    setName("");
    setFacilityType(FACILITY_TYPES[0]);
    setLongitude(null);
    setLatitude(null);
    setError(null);
  }, []);

  const openEdit = useCallback((poi: MunicipalPoi) => {
    setMode("edit");
    setEditing(poi);
    setName(poi.name);
    setFacilityType(poi.facility_type ?? FACILITY_TYPES[0]);
    setLongitude(poi.longitude);
    setLatitude(poi.latitude);
    setError(null);
  }, []);

  const onPick = useCallback((lng: number, lat: number) => {
    setLongitude(lng);
    setLatitude(lat);
  }, []);

  const exportCsv = useCallback(async () => {
    setExporting(true);
    setError(null);
    try {
      await downloadMunicipalPoisCsv();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("export_failed"));
    } finally {
      setExporting(false);
    }
  }, [t]);

  const downloadCsvTemplate = useCallback(() => {
    const blob = new Blob([MUNICIPAL_POI_CSV_TEMPLATE], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "facilities-template.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  }, []);

  const onCsvFileChange = useCallback(
    async (event: React.ChangeEvent<HTMLInputElement>) => {
      const file = event.target.files?.[0];
      event.target.value = "";
      if (!file) {
        return;
      }
      setImporting(true);
      setError(null);
      setImportResult(null);
      try {
        const result = await importMunicipalPoisCsv(file);
        setImportResult(result);
        await refresh();
      } catch (err) {
        setError(err instanceof Error ? err.message : t("import_failed"));
      } finally {
        setImporting(false);
      }
    },
    [refresh, t],
  );

  const submit = useCallback(async () => {
    if (!name.trim()) {
      setError(t("name_required"));
      return;
    }
    if (longitude == null || latitude == null) {
      setError(t("location_required"));
      return;
    }
    setSaving(true);
    setError(null);
    try {
      let saved: MunicipalPoi | null = null;
      if (mode === "create") {
        saved = await createMunicipalPoi({
          name: name.trim(),
          facility_type: facilityType,
          longitude,
          latitude,
        });
      } else if (mode === "edit" && editing) {
        saved = await updateMunicipalPoi(editing.local_id, {
          name: name.trim(),
          facility_type: facilityType,
          longitude,
          latitude,
        });
      }
      if (saved) {
        mergePoi(saved);
      }
      await refresh();
      resetForm();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("save_failed"));
    } finally {
      setSaving(false);
    }
  }, [
    name,
    facilityType,
    longitude,
    latitude,
    mode,
    editing,
    mergePoi,
    refresh,
    resetForm,
    t,
  ]);

  const remove = useCallback(
    async (poi: MunicipalPoi) => {
      if (!window.confirm(t("delete_confirm", { name: poi.name }))) {
        return;
      }
      setError(null);
      try {
        await deleteMunicipalPoi(poi.local_id);
        if (editing?.entity_id === poi.entity_id) {
          resetForm();
        }
        await refresh();
      } catch (err) {
        setError(err instanceof Error ? err.message : t("delete_failed"));
      }
    },
    [editing, refresh, resetForm, t],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Building2}
        title={t("title")}
        description={t("description")}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="outline" size="sm" onClick={() => void refresh()} disabled={loading}>
              {loading ? (
                <LoaderCircle className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <RefreshCw className="mr-2 h-4 w-4" />
              )}
              {tc("refresh")}
            </Button>
            <Button type="button" size="sm" onClick={openCreate} disabled={mode !== "closed"}>
              <Plus className="mr-2 h-4 w-4" />
              {t("add_facility")}
            </Button>
          </div>
        }
      />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{tc("error")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <p className="text-sm text-muted-foreground">
        {t("history_hint")}{" "}
        <Link href="/observations" className={LINK_HIGHLIGHT}>
          {t("history_link")}
        </Link>
        .
      </p>

      <Card>
        <CardHeader>
          <CardTitle>{t("import_title")}</CardTitle>
          <CardDescription>{t("import_description")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <p className="text-sm text-muted-foreground">
            {t("import_columns", { types: FACILITY_TYPES.join(", ") })}
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void exportCsv()}
              disabled={exporting || items.length === 0}
            >
              {exporting ? (
                <LoaderCircle className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <Download className="mr-2 h-4 w-4" />
              )}
              {t("export_csv")}
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={downloadCsvTemplate}>
              <Download className="mr-2 h-4 w-4" />
              {t("download_template")}
            </Button>
            <Label
              htmlFor="facilities-csv-import"
              className="inline-flex h-8 cursor-pointer items-center justify-center rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground hover:bg-primary/90 has-[:disabled]:opacity-50"
            >
              {importing ? (
                <LoaderCircle className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <FileUp className="mr-2 h-4 w-4" />
              )}
              {t("import_csv")}
              <Input
                id="facilities-csv-import"
                type="file"
                accept=".csv,text/csv"
                className="sr-only"
                disabled={importing}
                onChange={(event) => void onCsvFileChange(event)}
              />
            </Label>
          </div>
          {importResult ? (
            <p className="text-sm text-muted-foreground">
              {t("import_summary", {
                created: importResult.created,
                failed: importResult.failed,
              })}
            </p>
          ) : null}
          {importResult && importResult.rows.some((row) => row.status === "failed") ? (
            <ImportErrors rows={importResult.rows} failedLabel={t("import_row_failed")} />
          ) : null}
        </CardContent>
      </Card>

      {mode !== "closed" ? (
        <Card>
          <CardHeader>
            <CardTitle>{mode === "create" ? t("create_title") : t("edit_title")}</CardTitle>
            <CardDescription>{t("map_hint")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-muted-foreground">
              {t("municipality_scope", { municipality: municipalityLabel(homePilot) })}
            </p>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="poi-name">{t("name")}</Label>
                <Input id="poi-name" value={name} onChange={(e) => setName(e.target.value)} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="poi-type">{t("facility_type")}</Label>
                <Select
                  value={facilityType}
                  onValueChange={(value) => {
                    if (value) {
                      setFacilityType(value);
                    }
                  }}
                >
                  <SelectTrigger id="poi-type">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {FACILITY_TYPES.map((type) => (
                      <SelectItem key={type} value={type}>
                        {t(`facility_${type}`)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>

            <CoordsDisplay
              latitude={latitude}
              longitude={longitude}
              latitudeLabel={t("latitude")}
              longitudeLabel={t("longitude")}
            />

            <PoiPickerMap
              pilot={mapPilot}
              latitude={latitude}
              longitude={longitude}
              onPick={onPick}
              existing={existingForMap}
            />

            <div className="flex flex-wrap gap-2">
              <Button type="button" onClick={() => void submit()} disabled={saving}>
                {saving ? <LoaderCircle className="mr-2 h-4 w-4 animate-spin" /> : null}
                {tc("save")}
              </Button>
              <Button type="button" variant="outline" onClick={resetForm} disabled={saving}>
                {tc("cancel")}
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Building2 className="h-5 w-5" />
            {t("list_title")}
          </CardTitle>
          <CardDescription>{t("list_description")}</CardDescription>
        </CardHeader>
        <CardContent>
          {items.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("empty")}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[36rem] text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="pb-2 pr-3 font-medium">{t("name")}</th>
                    <th className="pb-2 pr-3 font-medium">{t("facility_type")}</th>
                    <th className="pb-2 pr-3 font-medium">{t("pilot_case")}</th>
                    <th className="pb-2 pr-3 font-medium">{t("coordinates")}</th>
                    <th className="pb-2 font-medium">{t("actions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((poi) => (
                    <tr key={poi.entity_id} className="border-b border-border/60">
                      <td className="py-2 pr-3 font-medium">{poi.name}</td>
                      <td className="py-2 pr-3">
                        {poi.facility_type ? t(`facility_${poi.facility_type}`) : "—"}
                      </td>
                      <td className="py-2 pr-3">
                        {poi.pilot_case ? municipalityLabel(normalizePilotRealm(poi.pilot_case)) : "—"}
                      </td>
                      <td className="py-2 pr-3 font-mono text-xs">
                        {formatCoord(poi.latitude)}, {formatCoord(poi.longitude)}
                      </td>
                      <td className="py-2">
                        <div className="flex gap-1">
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            aria-label={t("edit")}
                            onClick={() => openEdit(poi)}
                          >
                            <Pencil className="h-4 w-4" />
                          </Button>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            aria-label={t("delete")}
                            onClick={() => void remove(poi)}
                          >
                            <Trash2 className="h-4 w-4 text-destructive" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function ImportErrors({
  rows,
  failedLabel,
}: {
  rows: MunicipalPoiImportResponse["rows"];
  failedLabel: string;
}) {
  const failures = rows.filter((row) => row.status === "failed");
  if (failures.length === 0) {
    return null;
  }
  return (
    <ul className="max-h-40 list-disc space-y-1 overflow-y-auto pl-5 text-sm text-destructive">
      {failures.map((row) => (
        <li key={`${row.line}-${row.name ?? ""}`}>
          {failedLabel}: line {row.line}
          {row.name ? ` (${row.name})` : ""} — {row.error}
        </li>
      ))}
    </ul>
  );
}

function CoordsDisplay({
  latitude,
  longitude,
  latitudeLabel,
  longitudeLabel,
}: {
  latitude: number | null;
  longitude: number | null;
  latitudeLabel: string;
  longitudeLabel: string;
}) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 text-sm text-muted-foreground">
      <p>
        {latitudeLabel}:{" "}
        <span className="font-mono text-foreground">{formatCoord(latitude)}</span>
      </p>
      <p>
        {longitudeLabel}:{" "}
        <span className="font-mono text-foreground">{formatCoord(longitude)}</span>
      </p>
    </div>
  );
}