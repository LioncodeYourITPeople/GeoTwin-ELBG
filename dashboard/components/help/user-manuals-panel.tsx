"use client";

import { BookOpen, ChevronLeft } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

import { MarkdownContent } from "@/components/help/markdown-content";
import { PageHeader } from "@/components/page-header";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import type { UserManualEntry } from "@/lib/user-manuals-shared";
import { manualHref } from "@/lib/user-manuals-shared";
import { LINK_HIGHLIGHT } from "@/lib/theme-highlights";

type UserManualsIndexProps = {
  manuals: UserManualEntry[];
  overviewContent: string;
};

export function UserManualsIndex({
  manuals,
  overviewContent,
}: UserManualsIndexProps) {
  const t = useTranslations("help");
  const guideCards = manuals.filter((manual) => manual.slug !== "readme");

  return (
    <>
      <PageHeader
        icon={BookOpen}
        title={t("title")}
        description={t("description")}
      />

      <Separator className="my-8" />

      <MarkdownContent content={overviewContent} />

      {guideCards.length > 0 ? (
        <>
          <Separator className="my-8" />
          <section className="space-y-4">
            <h2 className="text-lg font-semibold tracking-tight">
              {t("all_guides")}
            </h2>
            <div className="grid gap-4 sm:grid-cols-2">
              {guideCards.map((manual) => (
                <Card key={manual.slug} className="border-border/70">
                  <CardHeader>
                    <CardTitle>{manual.title}</CardTitle>
                    <CardDescription>
                      <Link
                        href={manualHref(manual.slug)}
                        className={LINK_HIGHLIGHT}
                      >
                        {t("open_guide")}
                      </Link>
                    </CardDescription>
                  </CardHeader>
                </Card>
              ))}
            </div>
          </section>
        </>
      ) : null}
    </>
  );
}

type UserManualPageProps = {
  title: string;
  content: string;
  slug: string;
};

export function UserManualPage({ title, content, slug }: UserManualPageProps) {
  const t = useTranslations("help");

  return (
    <>
      <div className="mb-6">
        <Link
          href="/help"
          className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ChevronLeft className="size-4" aria-hidden />
          {t("back_to_guides")}
        </Link>
      </div>

      <PageHeader icon={BookOpen} title={title} />

      <Separator className="my-8" />

      <article aria-labelledby={`manual-${slug}`}>
        <span id={`manual-${slug}`} className="sr-only">
          {title}
        </span>
        <MarkdownContent content={content} />
      </article>
    </>
  );
}
