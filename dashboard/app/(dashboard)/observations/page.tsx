import { ObservationsPanel } from "@/components/observations/observations-panel";
import { getCurrentUser } from "@/lib/session";

export default async function ObservationsPage() {
  const user = await getCurrentUser();
  return <ObservationsPanel user={user} />;
}
