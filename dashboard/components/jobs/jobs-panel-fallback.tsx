"use client";

import { ListTodo, LoaderCircle } from "lucide-react";
import { useTranslations } from "next-intl";

import { PageHeader } from "@/components/page-header";

/** Skeleton shown while `useSearchParams` suspends; matches JobsPanel loading layout. */
export function JobsPanelFallback() {
  const t = useTranslations("jobs");

  return (
    <div className="space-y-6">
      <PageHeader
        icon={ListTodo}
        title={t("page_title")}
        description={t("page_desc")}
      />
      <div className="flex justify-center rounded-lg border border-border/70 py-16 text-muted-foreground">
        <LoaderCircle className="size-6 animate-spin" aria-hidden />
      </div>
    </div>
  );
}