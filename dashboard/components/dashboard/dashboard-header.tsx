"use client";

import Link from "next/link";
import { Menu, X } from "lucide-react";
import { useState } from "react";

import {
  DashboardNavDesktop,
  DashboardNavMobile,
} from "@/components/dashboard/dashboard-nav";
import { LogoutButton } from "@/components/dashboard/logout-button";
import { AppBrand } from "@/components/app-brand";
import { Button } from "@/components/ui/button";
import { getUserInitials } from "@/lib/dashboard-nav";
import type { AuthUser } from "@/lib/session";

type DashboardHeaderProps = {
  user: AuthUser;
  activePath?: string;
};

export function DashboardHeader({ user, activePath = "/" }: DashboardHeaderProps) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const displayName =
    user.name ?? user.username ?? user.email ?? "GeoTwin user";
  const initials = getUserInitials(displayName);

  return (
    <header className="sticky top-0 z-50 border-b border-border/80 bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/85">
      <div className="relative mx-auto flex h-14 w-full max-w-7xl items-center gap-3 px-4 sm:gap-4 sm:px-6">
        <Link href="/" className="shrink-0 transition-opacity hover:opacity-80">
          <AppBrand size="sm" />
        </Link>

        <div className="hidden flex-1 justify-center lg:flex">
          <DashboardNavDesktop activePath={activePath} />
        </div>

        <div className="flex flex-1 items-center justify-end gap-2 sm:gap-3 lg:flex-none">
          <div
            className="hidden items-center gap-2.5 rounded-lg border border-border/60 bg-muted/25 py-1 pl-1 pr-2.5 md:flex"
            title={user.email ?? displayName}
          >
            <div
              className="flex size-7 shrink-0 items-center justify-center rounded-md bg-primary/10 text-xs font-semibold text-primary"
              aria-hidden
            >
              {initials}
            </div>
            <div className="hidden min-w-0 text-left lg:block">
              <p className="max-w-[10rem] truncate text-sm font-medium leading-tight">
                {displayName}
              </p>
              {user.email ? (
                <p className="max-w-[10rem] truncate text-xs text-muted-foreground">
                  {user.email}
                </p>
              ) : null}
            </div>
          </div>
          <LogoutButton />
          <Button
            type="button"
            variant="outline"
            size="icon-sm"
            className="lg:hidden"
            aria-expanded={mobileNavOpen}
            aria-controls="dashboard-mobile-nav"
            aria-label={
              mobileNavOpen ? "Close navigation menu" : "Open navigation menu"
            }
            onClick={() => setMobileNavOpen((open) => !open)}
          >
            {mobileNavOpen ? (
              <X className="size-4" />
            ) : (
              <Menu className="size-4" />
            )}
          </Button>
        </div>
      </div>

      <DashboardNavMobile
        activePath={activePath}
        open={mobileNavOpen}
        onOpenChange={setMobileNavOpen}
      />
    </header>
  );
}
