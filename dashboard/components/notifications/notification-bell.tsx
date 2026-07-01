"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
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

export function NotificationBell({ initialUnreadCount = 0 }: NotificationBellProps) {
  const [open, setOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(initialUnreadCount);
  const [loading, setLoading] = useState(false);
  const [notifications, setNotifications] = useState<
    NotificationListResponse["notifications"]
  >([]);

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
    const interval = window.setInterval(() => {
      void refreshCount();
    }, 60_000);
    return () => window.clearInterval(interval);
  }, [refreshCount]);

  const toggleOpen = async () => {
    const next = !open;
    setOpen(next);
    if (next) {
      await Promise.all([refreshCount(), loadNotifications()]);
    }
  };

  const markRead = async (notificationId: string) => {
    await fetch(`/api/backend/api/notifications/${notificationId}/read`, {
      method: "POST",
      cache: "no-store",
    });
    await refreshCount();
    await loadNotifications();
  };

  return (
    <div className="relative">
      <Button
        type="button"
        variant="outline"
        size="icon-sm"
        aria-label="Notifications"
        aria-expanded={open}
        onClick={() => void toggleOpen()}
      >
        <Bell className="size-4" />
        {unreadCount > 0 ? (
          <span className="absolute -right-1 -top-1 flex size-4 items-center justify-center rounded-full bg-rose-600 text-[10px] font-bold text-white">
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        ) : null}
      </Button>

      {open ? (
        <>
          <button
            type="button"
            className="fixed inset-0 z-40 cursor-default"
            aria-label="Close notifications"
            onClick={() => setOpen(false)}
          />
          <div className="absolute right-0 z-50 mt-2 w-80 rounded-lg border border-border bg-background shadow-lg">
            <div className="border-b px-3 py-2 text-sm font-medium">Notifications</div>
            <div className="max-h-80 overflow-y-auto">
              {loading ? (
                <div className="flex items-center justify-center py-6 text-muted-foreground">
                  <LoaderCircle className="size-4 animate-spin" />
                </div>
              ) : notifications.length === 0 ? (
                <p className="px-3 py-4 text-sm text-muted-foreground">No notifications.</p>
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
                      <div className="mt-2 flex gap-2">
                        {item.proposal_id ? (
                          <Link
                            href={`/proposals/${item.proposal_id}`}
                            className="text-xs underline-offset-4 hover:underline"
                            onClick={() => {
                              void markRead(item.notification_id);
                              setOpen(false);
                            }}
                          >
                            View proposal
                          </Link>
                        ) : null}
                        {!item.read_at ? (
                          <button
                            type="button"
                            className="text-xs text-muted-foreground underline-offset-4 hover:underline"
                            onClick={() => void markRead(item.notification_id)}
                          >
                            Mark read
                          </button>
                        ) : null}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}
