"use client";

import { Wrench } from "lucide-react";
import { useTranslations } from "next-intl";

import { PageHeader } from "@/components/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

import { BrokerSetupTool } from "./broker-setup-tool";
import { CollectedDataTool } from "./collected-data-tool";
import { HistoryGapsTool } from "./history-gaps-tool";
import { IngestionPipelinesTool } from "./ingestion-pipelines-tool";
import { MapLayersTool } from "./map-layers-tool";
import { BackupRestoreTool } from "./backup-restore-tool";
import { PreflightTool } from "./preflight-tool";

export function ToolsPanel() {
  const t = useTranslations("tools");

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Wrench}
        title={t("page_title")}
        description={t("page_description")}
      />
      <Tabs defaultValue="history-gaps">
        <TabsList className="flex h-auto flex-wrap gap-1">
          <TabsTrigger value="history-gaps">{t("tab_history_gaps")}</TabsTrigger>
          <TabsTrigger value="ingestion">{t("tab_ingestion")}</TabsTrigger>
          <TabsTrigger value="map-layers">{t("tab_map_layers")}</TabsTrigger>
          <TabsTrigger value="broker">{t("tab_broker")}</TabsTrigger>
          <TabsTrigger value="preflight">{t("tab_preflight")}</TabsTrigger>
          <TabsTrigger value="clear-data">{t("tab_clear_data")}</TabsTrigger>
          <TabsTrigger value="backup">{t("tab_backup")}</TabsTrigger>
        </TabsList>
        <TabsContent value="history-gaps" className="mt-4">
          <HistoryGapsTool />
        </TabsContent>
        <TabsContent value="ingestion" className="mt-4">
          <IngestionPipelinesTool />
        </TabsContent>
        <TabsContent value="map-layers" className="mt-4">
          <MapLayersTool />
        </TabsContent>
        <TabsContent value="broker" className="mt-4">
          <BrokerSetupTool />
        </TabsContent>
        <TabsContent value="preflight" className="mt-4">
          <PreflightTool />
        </TabsContent>
        <TabsContent value="clear-data" className="mt-4">
          <CollectedDataTool />
        </TabsContent>
        <TabsContent value="backup" className="mt-4">
          <BackupRestoreTool />
        </TabsContent>
      </Tabs>
    </div>
  );
}