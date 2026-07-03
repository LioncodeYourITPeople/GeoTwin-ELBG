"use client";

import { Printer } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";

export function PrintBriefButton() {
  const t = useTranslations("scenarios");
  return (
    <Button type="button" onClick={() => window.print()}>
      <Printer className="size-4" />
      {t('print_pdf')}
    </Button>
  );
}
