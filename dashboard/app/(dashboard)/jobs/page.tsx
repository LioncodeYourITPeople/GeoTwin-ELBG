import { requireAdminUser } from "@/lib/require-admin";
import { JobsPanel } from "@/components/jobs/jobs-panel";

export default async function JobsPage() {
  await requireAdminUser();
  return <JobsPanel />;
}
