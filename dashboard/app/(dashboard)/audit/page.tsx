import { AuditPanel } from "@/components/audit/audit-panel";
import { requireAdminUser } from "@/lib/require-admin";

export const dynamic = "force-dynamic";

export default async function AuditPage() {
  await requireAdminUser();
  return <AuditPanel />;
}