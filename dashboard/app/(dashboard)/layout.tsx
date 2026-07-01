import { redirect } from "next/navigation";

import { DashboardChrome } from "@/components/dashboard/dashboard-chrome";
import { getCurrentUser } from "@/lib/session";

export default async function DashboardLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login");
  }

  let initialUnreadCount = 0;
  try {
    const { backendJson } = await import("@/lib/backend");
    const unread = await backendJson<{ count: number }>(
      "/api/notifications/unread-count",
    );
    initialUnreadCount = unread.count;
  } catch {
    initialUnreadCount = 0;
  }

  return (
    <DashboardChrome user={user} initialUnreadCount={initialUnreadCount}>
      {children}
    </DashboardChrome>
  );
}
