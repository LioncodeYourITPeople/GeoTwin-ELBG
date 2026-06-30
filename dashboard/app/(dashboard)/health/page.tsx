import { HealthPanel } from "@/components/health/health-panel";
import { checkPlatformHealth } from "@/lib/health";

export default async function HealthPage() {
  const health = await checkPlatformHealth();

  return <HealthPanel initialHealth={health} />;
}
