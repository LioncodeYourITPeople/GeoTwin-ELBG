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

  return (
    <DashboardChrome user={user}>
      {children}
    </DashboardChrome>
  );
}
