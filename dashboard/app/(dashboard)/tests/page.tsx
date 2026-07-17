import { ApiTestHub } from "@/components/api-test/api-test-hub";
import { requireAdminUser } from "@/lib/require-admin";

export default async function TestsHubPage() {
  await requireAdminUser();
  return <ApiTestHub />;
}
