"use client";

import { Menu } from "lucide-react";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";
import { useTranslations } from "next-intl";

import { AppBrand } from "@/components/app-brand";
import { DashboardSidebar } from "@/components/dashboard/dashboard-sidebar";
import { LocaleThemeControls } from "@/components/locale-theme-controls";
import { LogoutButton } from "@/components/dashboard/logout-button";
import { NotificationBell } from "@/components/notifications/notification-bell";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { AuthUser } from "@/lib/session";

type DashboardChromeProps = {
  user: AuthUser;
  children: ReactNode;
  initialUnreadCount?: number;
};

export function DashboardChrome({
  user,
  children,
  initialUnreadCount = 0,
}: DashboardChromeProps) {
  const t = useTranslations("common");
  const pathname = usePathname();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const mainClassName = pathname === "/map" ? "max-w-7xl" : undefined;

  return (
    <div className="flex min-h-full bg-muted/20">
      <DashboardSidebar
        user={user}
        activePath={pathname}
        mobileOpen={mobileNavOpen}
        onMobileOpenChange={setMobileNavOpen}
        initialUnreadCount={initialUnreadCount}
      />

      <div className="flex min-w-0 flex-1 flex-col lg:pl-60">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-border/80 bg-background/95 px-4 backdrop-blur supports-[backdrop-filter]:bg-background/85 sm:px-6 lg:hidden">
          <Button
            type="button"
            variant="outline"
            size="icon-sm"
            aria-expanded={mobileNavOpen}
            aria-controls="dashboard-mobile-nav"
            aria-label={
              mobileNavOpen ? t("close_nav") : t("open_nav")
            }
            onClick={() => setMobileNavOpen((open) => !open)}
          >
            <Menu className="size-4" />
          </Button>
          <AppBrand size="sm" />
          <div className="ml-auto flex items-center gap-2">
            <LocaleThemeControls />
            <NotificationBell initialUnreadCount={initialUnreadCount} />
            <LogoutButton />
          </div>
        </header>

        <main
          className={cn(
            "mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-8 sm:px-6",
            mainClassName,
          )}
        >
          {children}
        </main>
      </div>
    </div>
  );
}
