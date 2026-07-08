"use client";

import { cn } from "@/lib/utils";

type TogglePillProps = {
  pressed: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: React.ReactNode;
  className?: string;
  "aria-label"?: string;
};

export function TogglePill({
  pressed,
  disabled,
  onClick,
  children,
  className,
  "aria-label": ariaLabel,
}: TogglePillProps) {
  return (
    <button
      type="button"
      disabled={disabled}
      aria-pressed={pressed}
      aria-label={ariaLabel}
      onClick={onClick}
      className={cn(
        "rounded-full border px-3 py-1 text-xs capitalize transition-colors",
        "focus-visible:border-ring focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
        "disabled:opacity-50 disabled:cursor-not-allowed",
        pressed
          ? "border-primary bg-primary/10 text-primary"
          : "border-border text-muted-foreground hover:border-primary/40",
        className,
      )}
    >
      {children}
    </button>
  );
}
