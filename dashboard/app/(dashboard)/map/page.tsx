"use client";

import { LayersMapPanel } from "@/components/map/layers-map-panel";
import { useTranslations } from "next-intl";

export default function MapPage() {
  const t = useTranslations("map");

  return (
    <LayersMapPanel
      pageTitle={t("page_title_environmental")}
      pageDescription={t("page_desc_environmental")}
    />
  );
}
