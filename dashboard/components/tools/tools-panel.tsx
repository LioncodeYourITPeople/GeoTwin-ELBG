"use client";

import { Wrench } from "lucide-react";
import { useTranslations } from "next-intl";

import { PageHeader } from "@/components/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

import { HistoryGapsTool } from "./history-gaps-tool";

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
        <TabsList>
          <TabsTrigger value="history-gaps">{t("tab_history_gaps")}</TabsTrigger>
        </TabsList>
        <TabsContent value="history-gaps" className="mt-4">
          <HistoryGapsTool />
        </TabsContent>
      </Tabs>
    </div>
  );
}