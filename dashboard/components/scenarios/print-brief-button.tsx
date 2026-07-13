"use client";

import { Printer } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";

export function PrintBriefButton() {
  const t = useTranslations("scenarios");

  function handlePrint() {
    document.body.classList.add("printing-scenario-brief");
    const cleanup = () => {
      document.body.classList.remove("printing-scenario-brief");
      window.removeEventListener("afterprint", cleanup);
    };
    window.addEventListener("afterprint", cleanup);
    window.print();
  }

  return (
    <Button type="button" className="print:hidden" onClick={handlePrint}>
      <Printer className="size-4" />
      {t("print_pdf")}
    </Button>
  );
}
