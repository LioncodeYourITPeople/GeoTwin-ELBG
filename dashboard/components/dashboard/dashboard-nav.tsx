"use client";

import Link from "next/link";
import { useEffect } from "react";

import { Separator } from "@/components/ui/separator";
import {
  DASHBOARD_NAV_GROUPS,
  getDashboardNavLabel,
  isDashboardNavActive,
} from "@/lib/dashboard-nav";
import { cn } from "@/lib/utils";

type DashboardNavProps = {
  activePath: string;
};

const navLinkClass =
  "rounded-md px-2.5 py-1.5 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/50";

function NavLink({
  href,
  label,
  fullLabel,
  active,
  className,
}: {
  href: string;
  label: string;
  fullLabel: string;
  active: boolean;
  className?: string;
}) {
  return (
    <Link
      href={href}
      title={fullLabel}
      aria-current={active ? "page" : undefined}
      className={cn(
        navLinkClass,
        active
          ? "bg-background font-medium text-foreground shadow-sm"
          : "text-muted-foreground hover:bg-background/70 hover:text-foreground",
        className,
      )}
    >
      <span className="xl:hidden">{label}</span>
      <span className="hidden xl:inline">{fullLabel}</span>
    </Link>
  );
}

export function DashboardNavDesktop({ activePath }: DashboardNavProps) {
  return (
    <nav aria-label="Main" className="flex items-center">
      <div className="flex items-center gap-0.5 rounded-lg border border-border/60 bg-muted/35 p-1">
        {DASHBOARD_NAV_GROUPS.map((group, groupIndex) => (
          <div key={group.id} className="flex items-center gap-0.5">
            {groupIndex > 0 ? (
              <Separator
                orientation="vertical"
                className="mx-0.5 h-5 bg-border/80"
              />
            ) : null}
            {group.items.map((item) => (
              <NavLink
                key={item.href}
                href={item.href}
                label={getDashboardNavLabel(item, true)}
                fullLabel={item.label}
                active={isDashboardNavActive(item.href, activePath)}
              />
            ))}
          </div>
        ))}
      </div>
    </nav>
  );
}

type DashboardNavMobileProps = DashboardNavProps & {
  open: boolean;
  onOpenChange: (open: boolean) => void;
};

export function DashboardNavMobile({
  activePath,
  open,
  onOpenChange,
}: DashboardNavMobileProps) {
  useEffect(() => {
    onOpenChange(false);
  }, [activePath, onOpenChange]);

  useEffect(() => {
    if (!open) {
      return;
    }

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onOpenChange(false);
      }
    }

    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open, onOpenChange]);

  if (!open) {
    return null;
  }

  return (
    <>
      <button
        type="button"
        aria-label="Close navigation menu"
        className="fixed inset-0 z-40 bg-foreground/15 backdrop-blur-[1px]"
        onClick={() => onOpenChange(false)}
      />
      <nav
        id="dashboard-mobile-nav"
        aria-label="Main"
        className="absolute inset-x-0 top-full z-50 border-b border-border/80 bg-background shadow-lg"
      >
        <div className="mx-auto max-w-7xl space-y-4 px-4 py-4 sm:px-6">
          {DASHBOARD_NAV_GROUPS.map((group) => (
            <div key={group.id} className="space-y-1">
              <p className="px-2 text-[0.65rem] font-semibold uppercase tracking-wider text-muted-foreground">
                {group.label}
              </p>
              <ul className="space-y-0.5">
                {group.items.map((item) => {
                  const active = isDashboardNavActive(item.href, activePath);
                  const Icon = item.icon;

                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        aria-current={active ? "page" : undefined}
                        className={cn(
                          "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors",
                          active
                            ? "bg-accent/40 font-medium text-foreground"
                            : "text-muted-foreground hover:bg-muted/60 hover:text-foreground",
                        )}
                        onClick={() => onOpenChange(false)}
                      >
                        <Icon className="size-4 shrink-0 opacity-80" />
                        {item.label}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
      </nav>
    </>
  );
}
