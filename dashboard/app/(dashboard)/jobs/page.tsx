import { Suspense } from "react";

import { JobsPanel } from "@/components/jobs/jobs-panel";
import { requireAdminUser } from "@/lib/require-admin";

export default async function JobsPage() {
  await requireAdminUser();
  return (
    <Suspense fallback={null}>
      <JobsPanel />
    </Suspense>
  );
}
