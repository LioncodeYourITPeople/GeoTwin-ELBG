import { redirect } from "next/navigation";

import { DashboardChrome } from "@/components/dashboard/dashboard-chrome";
import { hiddenSidecarHrefs } from "@/lib/sidecar-probe";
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

  const hiddenHrefs = await hiddenSidecarHrefs();

  return (
    <DashboardChrome user={user} hiddenHrefs={hiddenHrefs}>
      {children}
    </DashboardChrome>
  );
}
