"use client";

import { useId } from "react";

import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";

type FilterSelectProps = React.ComponentProps<"select"> & {
  label: string;
};

export function FilterSelect({
  label,
  className,
  id,
  ...props
}: FilterSelectProps) {
  const autoId = useId();
  const selectId = id ?? autoId;

  return (
    <>
      <Label htmlFor={selectId} className="sr-only">
        {label}
      </Label>
      <select id={selectId} className={cn(className)} {...props} />
    </>
  );
}
