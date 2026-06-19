import { redirect } from "next/navigation";

import { ApiTestHub } from "@/components/api-test/api-test-hub";
import { DashboardHeader } from "@/components/dashboard/dashboard-header";
import { getCurrentUser } from "@/lib/session";

export default async function TestsHubPage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login?next=/tests");
  }

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <DashboardHeader user={user} activePath="/tests" />
      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-8 sm:px-6">
        <ApiTestHub />
      </main>
    </div>
  );
}
