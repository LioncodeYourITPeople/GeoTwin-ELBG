"use client";

import { useId, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { useTranslations } from "next-intl";

import { cn } from "@/lib/utils";

type ChartColumn<T> = {
  key: keyof T & string;
  header: string;
  format?: (value: T[keyof T]) => string;
};

type ChartWithTableProps<T extends Record<string, unknown>> = {
  title?: string;
  ariaLabel: string;
  data: T[];
  columns: ChartColumn<T>[];
  height?: number;
  children: React.ReactNode;
  className?: string;
};

export function ChartWithTable<T extends Record<string, unknown>>({
  title,
  ariaLabel,
  data,
  columns,
  height = 220,
  children,
  className,
}: ChartWithTableProps<T>) {
  const t = useTranslations("common");
  const tableId = useId();
  const [showTable, setShowTable] = useState(false);

  return (
    <div className={cn("space-y-2", className)}>
      <div className={cn("flex items-center gap-2", title ? "justify-between" : "justify-end")}>
        {title ? <h4 className="text-sm font-medium">{title}</h4> : null}
        <button
          type="button"
          aria-expanded={showTable}
          aria-controls={tableId}
          onClick={() => setShowTable((value) => !value)}
          className="print:hidden inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground transition-colors hover:bg-muted/60 hover:text-foreground focus-visible:border-ring focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          {showTable ? t("hide_data_table") : t("show_data_table")}
          {showTable ? <ChevronUp className="size-3" aria-hidden /> : <ChevronDown className="size-3" aria-hidden />}
        </button>
      </div>
      <div
        role="img"
        aria-label={ariaLabel}
        style={{ height }}
        className="w-full"
      >
        {children}
      </div>
      {showTable ? (
        <div id={tableId} className="overflow-x-auto rounded-lg border border-border/70">
          <table className="w-full min-w-[280px] text-left text-xs">
            <caption className="sr-only">{ariaLabel}</caption>
            <thead className="border-b border-border/70 bg-muted/30">
              <tr>
                {columns.map((column) => (
                  <th key={column.key} scope="col" className="px-3 py-2 font-medium">
                    {column.header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.map((row, index) => (
                <tr key={index} className="border-b border-border/50 last:border-0">
                  {columns.map((column) => {
                    const value = row[column.key];
                    return (
                      <td key={column.key} className="px-3 py-2">
                        {column.format
                          ? column.format(value)
                          : value === null || value === undefined
                            ? "—"
                            : String(value)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
