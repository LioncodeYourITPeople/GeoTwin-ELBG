import { HealthPanel } from "@/components/health/health-panel";
import { checkPlatformHealth } from "@/lib/health";
import { getCurrentUser } from "@/lib/session";

export default async function HealthPage() {
  const [health, user] = await Promise.all([
    checkPlatformHealth(),
    getCurrentUser(),
  ]);

  return <HealthPanel initialHealth={health} userRoles={user?.roles ?? []} />;
}
