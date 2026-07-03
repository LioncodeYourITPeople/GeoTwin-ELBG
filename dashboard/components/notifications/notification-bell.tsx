"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useTranslations } from "next-intl";
import { Bell, LoaderCircle } from "lucide-react";

import { Button } from "@/components/ui/button";
import type {
  NotificationListResponse,
  UnreadCountResponse,
} from "@/lib/proposal-types";
import { cn } from "@/lib/utils";

type NotificationBellProps = {
  initialUnreadCount?: number;
};

type PanelPosition = {
  top: number;
  left: number;
  width: number;
  maxHeight: number;
};

const PANEL_WIDTH = 320;
const VIEWPORT_MARGIN = 8;
const MIN_PANEL_HEIGHT = 120;

function computePanelPosition(trigger: HTMLElement): PanelPosition {
  const width = Math.min(PANEL_WIDTH, window.innerWidth - VIEWPORT_MARGIN * 2);
  const rect = trigger.getBoundingClientRect();
  const spaceBelow = window.innerHeight - rect.bottom - VIEWPORT_MARGIN;
  const spaceAbove = rect.top - VIEWPORT_MARGIN;
  const openAbove = spaceBelow < MIN_PANEL_HEIGHT && spaceAbove > spaceBelow;

  const maxHeight = Math.min(
    320,
    Math.max(MIN_PANEL_HEIGHT, (openAbove ? spaceAbove : spaceBelow) - VIEWPORT_MARGIN),
  );

  const top = openAbove
    ? Math.max(VIEWPORT_MARGIN, rect.top - maxHeight - VIEWPORT_MARGIN)
    : Math.min(
        window.innerHeight - maxHeight - VIEWPORT_MARGIN,
        rect.bottom + VIEWPORT_MARGIN,
      );

  let left = rect.right - width;
  left = Math.max(
    VIEWPORT_MARGIN,
    Math.min(left, window.innerWidth - width - VIEWPORT_MARGIN),
  );

  return { top, left, width, maxHeight };
}

export function NotificationBell({ initialUnreadCount = 0 }: NotificationBellProps) {
  const t = useTranslations("notification");
  const triggerRef = useRef<HTMLSpanElement>(null);
  const [open, setOpen] = useState(false);
  const [panelPosition, setPanelPosition] = useState<PanelPosition | null>(null);
  const [unreadCount, setUnreadCount] = useState(initialUnreadCount);
  const [loading, setLoading] = useState(false);
  const [notifications, setNotifications] = useState<
    NotificationListResponse["notifications"]
  >([]);

  const syncPanelPosition = useCallback(() => {
    const trigger = triggerRef.current;
    if (!trigger) return;
    setPanelPosition(computePanelPosition(trigger));
  }, []);

  const refreshCount = useCallback(async () => {
    try {
      const response = await fetch("/api/backend/api/notifications/unread-count", {
        cache: "no-store",
      });
      if (!response.ok) return;
      const payload = (await response.json()) as UnreadCountResponse;
      setUnreadCount(payload.count);
    } catch {
      // ignore polling errors
    }
  }, []);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    try {
      const response = await fetch("/api/backend/api/notifications?limit=15", {
        cache: "no-store",
      });
      if (!response.ok) return;
      const payload = (await response.json()) as NotificationListResponse;
      setNotifications(payload.notifications);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!open) return;

    syncPanelPosition();
    const onLayoutChange = () => syncPanelPosition();
    window.addEventListener("resize", onLayoutChange);
    window.addEventListener("scroll", onLayoutChange, true);
    return () => {
      window.removeEventListener("resize", onLayoutChange);
      window.removeEventListener("scroll", onLayoutChange, true);
    };
  }, [open, syncPanelPosition, notifications.length, loading]);

  useEffect(() => {
    const interval = window.setInterval(() => {
      void refreshCount();
    }, 60_000);
    return () => window.clearInterval(interval);
  }, [refreshCount]);

  const closePanel = useCallback(() => {
    setOpen(false);
    setPanelPosition(null);
  }, []);

  const toggleOpen = async () => {
    if (open) {
      closePanel();
      return;
    }

    setOpen(true);
    requestAnimationFrame(() => syncPanelPosition());
    await Promise.all([refreshCount(), loadNotifications()]);
    requestAnimationFrame(() => syncPanelPosition());
  };

  const markRead = async (notificationId: string) => {
    await fetch(`/api/backend/api/notifications/${notificationId}/read`, {
      method: "POST",
      cache: "no-store",
    });
    await refreshCount();
    await loadNotifications();
  };

  const panel =
    open && panelPosition && typeof document !== "undefined"
      ? createPortal(
          <>
            <button
              type="button"
              className="fixed inset-0 z-[100] cursor-default bg-transparent"
              aria-label={t('title')}
              onClick={closePanel}
            />
            <div
              role="dialog"
              aria-label={t('title')}
              className="fixed z-[110] flex flex-col overflow-hidden rounded-lg border border-border bg-background shadow-lg"
              style={{
                top: panelPosition.top,
                left: panelPosition.left,
                width: panelPosition.width,
                maxHeight: panelPosition.maxHeight,
              }}
            >
              <div className="shrink-0 border-b px-3 py-2 text-sm font-medium">
                {t('title')}
              </div>
              <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
                {loading ? (
                  <div className="flex items-center justify-center py-6 text-muted-foreground">
                    <LoaderCircle className="size-4 animate-spin" />
                  </div>
                ) : notifications.length === 0 ? (
                  <p className="px-3 py-4 text-sm text-muted-foreground">
                    {t('no_notifications')}
                  </p>
                ) : (
                  <ul>
                    {notifications.map((item) => (
                      <li
                        key={item.notification_id}
                        className={cn(
                          "border-b border-border/50 px-3 py-2 text-sm last:border-0",
                          !item.read_at && "bg-muted/40",
                        )}
                      >
                        <p className="font-medium leading-snug">{item.title}</p>
                        <p className="mt-0.5 line-clamp-2 text-xs text-muted-foreground">
                          {item.body}
                        </p>
                        <div className="mt-2 flex flex-wrap gap-2">
                          {item.proposal_id ? (
                            <Link
                              href={`/proposals/${item.proposal_id}`}
                              className="text-xs underline-offset-4 hover:underline"
                              onClick={() => {
                                void markRead(item.notification_id);
                                closePanel();
                              }}
                            >
                              {t('view_proposal')}
                            </Link>
                          ) : null}
                          {!item.read_at ? (
                            <button
                              type="button"
                              className="text-xs text-muted-foreground underline-offset-4 hover:underline"
                              onClick={() => void markRead(item.notification_id)}
                            >
                              {t('mark_read')}
                            </button>
                          ) : null}
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </>,
          document.body,
        )
      : null;

  return (
    <>
      <span ref={triggerRef} className="relative inline-flex">
        <Button
          type="button"
          variant="outline"
          size="icon-sm"
          aria-label={t('title')}
          aria-expanded={open}
          aria-haspopup="dialog"
          onClick={() => void toggleOpen()}
        >
          <Bell className="size-4" />
        </Button>
        {unreadCount > 0 ? (
          <span className="pointer-events-none absolute -right-1 -top-1 flex size-4 items-center justify-center rounded-full bg-rose-600 text-[10px] font-bold text-white">
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        ) : null}
      </span>
      {panel}
    </>
  );
}
