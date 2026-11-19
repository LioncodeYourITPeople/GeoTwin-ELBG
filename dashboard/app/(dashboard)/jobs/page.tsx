import { Suspense } from "react";

import { JobsPanel } from "@/components/jobs/jobs-panel";
import { JobsPanelFallback } from "@/components/jobs/jobs-panel-fallback";
import { requireAdminUser } from "@/lib/require-admin";

export const dynamic = "force-dynamic";

type JobsSearchParams = {
  job?: string | string[];
};

function firstParam(value: string | string[] | undefined): string | undefined {
  if (Array.isArray(value)) {
    return value[0];
  }
  return value;
}

function parseJobId(raw: string | undefined): number | null {
  if (!raw) {
    return null;
  }
  const id = Number.parseInt(raw, 10);
  return Number.isFinite(id) ? id : null;
}

export default async function JobsPage({
  searchParams,
}: {
  searchParams: Promise<JobsSearchParams>;
}) {
  await requireAdminUser();
  const params = await searchParams;
  const initialSelectedJobId = parseJobId(firstParam(params.job));

  return (
    <Suspense fallback={<JobsPanelFallback />}>
      <JobsPanel initialSelectedJobId={initialSelectedJobId} />
    </Suspense>
  );
}