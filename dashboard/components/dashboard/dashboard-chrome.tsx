"use client";

import { Menu } from "lucide-react";
import { usePathname } from "next/navigation";
import { useRef, useState, type ReactNode } from "react";
import { useTranslations } from "next-intl";

import { AppBrand } from "@/components/app-brand";
import { DashboardSidebar } from "@/components/dashboard/dashboard-sidebar";
import { LocaleThemeControls } from "@/components/locale-theme-controls";
import { LogoutButton } from "@/components/dashboard/logout-button";
import { NotificationBell } from "@/components/notifications/notification-bell";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { isFullWidthDashboardPath } from "@/lib/dashboard-full-width";
import { isScenarioBriefPath } from "@/lib/scenario-utils";
import type { AuthUser } from "@/lib/session";

type DashboardChromeProps = {
  user: AuthUser;
  children: ReactNode;
  initialUnreadCount?: number;
  hiddenHrefs?: readonly string[];
};

export function DashboardChrome({
  user,
  children,
  initialUnreadCount = 0,
  hiddenHrefs = [],
}: DashboardChromeProps) {
  const t = useTranslations("common");
  const pathname = usePathname();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const mobileNavTriggerRef = useRef<HTMLButtonElement>(null);
  const isMapPage = pathname === "/map";
  const isMlOpsPage =
    pathname === "/mlops" || pathname.startsWith("/mlops/");
  const isCatalogPage =
    pathname === "/catalog" || pathname.startsWith("/catalog/");
  const isFullWidthMain = isFullWidthDashboardPath(pathname);
  const standaloneBrief = isScenarioBriefPath(pathname);

  if (standaloneBrief) {
    return (
      <main id="main-content" tabIndex={-1} className="min-h-full bg-background">
        {children}
      </main>
    );
  }

  return (
    <div
      className={cn(
        "dashboard-shell flex min-h-full bg-muted/20",
        isMapPage && "lg:h-dvh lg:min-h-0 lg:overflow-hidden",
        (isMlOpsPage || isCatalogPage) && "lg:min-h-dvh",
      )}
    >
      <DashboardSidebar
        user={user}
        activePath={pathname}
        mobileOpen={mobileNavOpen}
        onMobileOpenChange={setMobileNavOpen}
        mobileNavTriggerRef={mobileNavTriggerRef}
        initialUnreadCount={initialUnreadCount}
        hiddenHrefs={hiddenHrefs}
      />

      <div
        className={cn(
          "dashboard-content-column flex min-w-0 flex-1 flex-col lg:pl-60",
          isMapPage && "min-h-0 overflow-hidden",
          (isMlOpsPage || isCatalogPage) && "min-h-0",
        )}
      >
        <header className="print:hidden sticky top-0 z-30 flex h-14 shrink-0 items-center gap-3 border-b border-border/80 bg-background/95 px-4 backdrop-blur supports-[backdrop-filter]:bg-background/85 sm:px-6 lg:hidden">
          <Button
            ref={mobileNavTriggerRef}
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
            <Menu className="size-4" aria-hidden />
          </Button>
          <AppBrand size="sm" />
          <div className="ml-auto flex items-center gap-2">
            <LocaleThemeControls />
            <NotificationBell initialUnreadCount={initialUnreadCount} />
            <LogoutButton />
          </div>
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className={cn(
            "mx-auto flex w-full flex-1 flex-col",
            isFullWidthMain
              ? cn(
                  "min-h-0 max-w-none",
                  isMapPage
                    ? "overflow-hidden px-3 py-3 sm:px-4 lg:px-5 lg:py-3 xl:px-6"
                    : "px-3 py-4 sm:px-4 lg:px-5 xl:px-6",
                )
              : "max-w-6xl px-4 py-8 sm:px-6",
          )}
        >
          {children}
        </main>
      </div>
    </div>
  );
}
