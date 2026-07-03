"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  BrainCircuit,
  Database,
  FlaskConical,
  FolderOpen,
  Layers,
  Satellite,
  User,
  Workflow,
} from "lucide-react";

import { highlightIconClass, LINK_HIGHLIGHT } from "@/lib/theme-highlights";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { PageHeader } from "@/components/page-header";
import { API_TEST_CATEGORIES } from "@/lib/api-test-presets";
import { cn } from "@/lib/utils";

const icons = {
  user: User,
  satellite: Satellite,
  folder: FolderOpen,
  workflow: Workflow,
  database: Database,
  layers: Layers,
  brain: BrainCircuit,
} as const;

export function ApiTestHub() {
  const t = useTranslations("api_test");

  return (
    <div className="space-y-6">
      <PageHeader
        icon={FlaskConical}
        title={t('page_title')}
        description={t('page_desc')}
      />

      <div className="grid gap-4 md:grid-cols-2">
        {API_TEST_CATEGORIES.map((category, index) => {
          const Icon = icons[category.icon as keyof typeof icons] ?? FlaskConical;
          const actionCount = category.sections.reduce(
            (total, section) => total + section.actions.length,
            0,
          );

          return (
            <Link key={category.id} href={category.href} className="block">
              <Card className="h-full border-border/70 transition-colors hover:border-primary/20 hover:bg-muted/20">
                <CardHeader>
                  <div
                    className={cn(
                      "mb-2 flex size-10 items-center justify-center rounded-lg",
                      highlightIconClass(index),
                    )}
                  >
                    <Icon className="size-5" />
                  </div>
                  <CardTitle>{category.title}</CardTitle>
                  <CardDescription>{category.description}</CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-muted-foreground">
                    {t('presets_count', { n: actionCount })}
                  </p>
                </CardContent>
              </Card>
            </Link>
          );
        })}
      </div>

      <Card className="border-border/70">
        <CardHeader>
          <CardTitle>{t('related_dashboards')}</CardTitle>
          <CardDescription>{t('related_desc')}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-4 text-sm">
          <Link
            href="/health"
            className={LINK_HIGHLIGHT}
          >
            {t('system_health')}
          </Link>
          <Link
            href="/ml"
            className={LINK_HIGHLIGHT}
          >
            {t('ml_jobs')}
          </Link>
          <Link
            href="/mlops"
            className={LINK_HIGHLIGHT}
          >
            {t('mlops')}
          </Link>
          <Link
            href="/flow-test"
            className={LINK_HIGHLIGHT}
          >
            {t('ngsi_ld_flow')}
          </Link>
        </CardContent>
      </Card>
    </div>
  );
}
