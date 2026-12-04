"use client";

import Link from "next/link";
import { useEffect, useRef, type RefObject } from "react";
import { useTranslations } from "next-intl";

import { HealthNavDot } from "@/components/dashboard/health-nav-dot";
import { AppBrand } from "@/components/app-brand";
import { LocaleThemeControls } from "@/components/locale-theme-controls";
import { LogoutButton } from "@/components/dashboard/logout-button";
import { NotificationBell } from "@/components/notifications/notification-bell";
import {
  DASHBOARD_NAV_GROUPS,
  filterDashboardNavGroups,
  getUserInitials,
  isDashboardNavActive,
  type DashboardNavItem,
} from "@/lib/dashboard-nav";
import { usePlatformHealthOverall } from "@/hooks/use-platform-health-overall";
import type { PlatformHealthOverall } from "@/lib/health-nav";
import { trapFocus } from "@/lib/focus-trap";
import { municipalityLabel } from "@/lib/pilots";
import { ACCOUNT_TYPE_TKEYS, getDashboardProfile } from "@/lib/roles";
import { cn } from "@/lib/utils";
import type { AuthUser } from "@/lib/session";

type DashboardSidebarProps = {
  user: AuthUser;
  activePath: string;
  mobileOpen: boolean;
  onMobileOpenChange: (open: boolean) => void;
  mobileNavTriggerRef?: RefObject<HTMLButtonElement | null>;
  initialUnreadCount?: number;
  hiddenHrefs?: readonly string[];
};

function SidebarNavLink({
  item,
  activePath,
  nested = false,
  onNavigate,
  platformHealthOverall,
}: {
  item: DashboardNavItem;
  activePath: string;
  nested?: boolean;
  onNavigate?: () => void;
  platformHealthOverall?: PlatformHealthOverall | null;
}) {
  const t = useTranslations("nav");
  const tHealth = useTranslations("health");
  const active = isDashboardNavActive(item.href, activePath, item.match);
  const Icon = item.icon;
  const label = item.tKey ? t(item.tKey) : item.label;
  const isHealthNav = item.href === "/health";
  const healthStatusLabel =
    isHealthNav && platformHealthOverall
      ? tHealth(
          platformHealthOverall === "healthy"
            ? "all_operational"
            : platformHealthOverall === "degraded"
              ? "degraded"
              : "unhealthy",
        )
      : null;

  return (
    <Link
      href={item.href}
      aria-current={active ? "page" : undefined}
      aria-label={
        healthStatusLabel ? `${label} (${healthStatusLabel})` : undefined
      }
      onClick={onNavigate}
      className={cn(
        "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
        nested ? "pl-9" : "",
        active
          ? "bg-primary/10 font-medium text-foreground"
          : "text-muted-foreground hover:bg-muted/60 hover:text-foreground",
      )}
    >
      <Icon className="size-4 shrink-0 opacity-80" aria-hidden />
      <span className="min-w-0 flex-1 truncate">{label}</span>
      {isHealthNav ? <HealthNavDot overall={platformHealthOverall ?? null} /> : null}
    </Link>
  );
}

function SidebarNavItem({
  item,
  activePath,
  onNavigate,
  platformHealthOverall,
}: {
  item: DashboardNavItem;
  activePath: string;
  onNavigate?: () => void;
  platformHealthOverall?: PlatformHealthOverall | null;
}) {
  return (
    <div className="space-y-0.5">
      <SidebarNavLink
        item={item}
        activePath={activePath}
        onNavigate={onNavigate}
        platformHealthOverall={platformHealthOverall}
      />
      {item.children ? (
        <div className="space-y-0.5">
          {item.children.map((child) => (
            <SidebarNavLink
              key={child.href}
              item={child}
              activePath={activePath}
              nested
              onNavigate={onNavigate}
            />
          ))}
        </div>
      ) : null}
    </div>
  );
}

function SidebarContent({
  user,
  activePath,
  onNavigate,
  initialUnreadCount,
  hiddenHrefs = [],
}: {
  user: AuthUser;
  activePath: string;
  onNavigate?: () => void;
  initialUnreadCount?: number;
  hiddenHrefs?: readonly string[];
}) {
  const tNav = useTranslations("nav");
  const tDash = useTranslations("dashboard");
  const displayName =
    user.name ?? user.username ?? user.email ?? tDash("geotwin_user");
  const initials = getUserInitials(displayName);
  const profile = getDashboardProfile(user.roles);
  const accountTypeKey = ACCOUNT_TYPE_TKEYS[profile];
  const pilotLabel =
    profile === "admin"
      ? tDash("all_pilots")
      : municipalityLabel(user.pilotCase ?? user.realm);
  const navGroups = filterDashboardNavGroups(
    DASHBOARD_NAV_GROUPS,
    user.roles,
    hiddenHrefs,
  );
  const platformHealthOverall = usePlatformHealthOverall();

  return (
    <div className="flex h-full flex-col">
      <div className="border-b border-border/60 px-4 py-4">
        <Link
          href="/"
          className="inline-block transition-opacity hover:opacity-80"
          onClick={onNavigate}
        >
          <AppBrand size="sm" />
        </Link>
      </div>

      <nav aria-label="Main" className="flex-1 overflow-y-auto px-3 py-4">
        <div className="space-y-6">
          {navGroups.map((group) => (
            <div key={group.id} className="space-y-1">
              <p className="px-3 text-[0.65rem] font-semibold uppercase tracking-wider text-muted-foreground">
                {group.tKey ? tNav(group.tKey) : group.label}
              </p>
              <div className="space-y-0.5">
                {group.items.map((item) => (
                  <SidebarNavItem
                    key={item.href}
                    item={item}
                    activePath={activePath}
                    onNavigate={onNavigate}
                    platformHealthOverall={platformHealthOverall}
                  />
                ))}
              </div>
            </div>
          ))}
        </div>
      </nav>

      <div className="border-t border-border/60 p-3">
        <Link
          href="/my-data"
          className="mb-3 flex items-center gap-2.5 rounded-lg border border-border/60 bg-muted/25 p-2.5 transition-colors hover:border-primary/30 hover:bg-muted/40"
          title={tDash("manage_account", { email: user.email ?? displayName })}
          aria-label={tDash("open_profile")}
          onClick={onNavigate}
        >
          <div
            className="flex size-8 shrink-0 items-center justify-center rounded-md bg-primary/10 text-xs font-semibold text-primary"
            aria-hidden
          >
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium leading-tight">
              {displayName}
            </p>
            <p className="truncate text-xs text-muted-foreground">
              {tDash(accountTypeKey)}
              {" · "}
              {pilotLabel}
            </p>
            {user.email ? (
              <p className="truncate text-[0.7rem] text-muted-foreground/80">
                {user.email}
              </p>
            ) : null}
          </div>
        </Link>
        <div className="mb-3 flex items-center justify-between">
          <LocaleThemeControls />
          <NotificationBell initialUnreadCount={initialUnreadCount} />
        </div>
        <LogoutButton className="w-full" />
      </div>
    </div>
  );
}

export function DashboardSidebar({
  user,
  activePath,
  mobileOpen,
  onMobileOpenChange,
  mobileNavTriggerRef,
  initialUnreadCount = 0,
  hiddenHrefs = [],
}: DashboardSidebarProps) {
  const t = useTranslations("common");
  const mobileNavRef = useRef<HTMLElement>(null);
  useEffect(() => {
    onMobileOpenChange(false);
  }, [activePath, onMobileOpenChange]);

  useEffect(() => {
    if (!mobileOpen) {
      return;
    }

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const releaseTrap = mobileNavRef.current
      ? trapFocus(mobileNavRef.current)
      : () => {};

    const trigger = mobileNavTriggerRef?.current;

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onMobileOpenChange(false);
      }
    }

    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKeyDown);
      releaseTrap();
      trigger?.focus();
    };
  }, [mobileOpen, mobileNavTriggerRef, onMobileOpenChange]);

  return (
    <>
      <aside className="print:hidden hidden w-60 shrink-0 border-r border-border/80 bg-background lg:fixed lg:inset-y-0 lg:z-40 lg:flex lg:flex-col">
        <SidebarContent
          user={user}
          activePath={activePath}
          initialUnreadCount={initialUnreadCount}
          hiddenHrefs={hiddenHrefs}
        />
      </aside>

      {mobileOpen ? (
        <>
          <button
            type="button"
            aria-label={t("close_nav")}
            className="no-print fixed inset-0 z-40 bg-foreground/15 backdrop-blur-[1px] lg:hidden"
            onClick={() => onMobileOpenChange(false)}
          />
          <aside
            id="dashboard-mobile-nav"
            ref={mobileNavRef}
            className="no-print fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-border/80 bg-background shadow-lg lg:hidden"
          >
            <SidebarContent
              user={user}
              activePath={activePath}
              onNavigate={() => onMobileOpenChange(false)}
              initialUnreadCount={initialUnreadCount}
              hiddenHrefs={hiddenHrefs}
            />
          </aside>
        </>
      ) : null}
    </>
  );
}
