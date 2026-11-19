import { requireAdminUser } from "@/lib/require-admin";
import { ToolsPanel } from "@/components/tools/tools-panel";

export default async function ToolsPage() {
  await requireAdminUser();
  return <ToolsPanel />;
}