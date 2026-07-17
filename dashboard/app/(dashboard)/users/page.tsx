import { UsersPanel } from "@/components/users/users-panel";
import { normalizePilotRealm } from "@/lib/pilots";
import { requireAdminUser } from "@/lib/require-admin";

export default async function UsersPage() {
  const user = await requireAdminUser();
  const initialRealm = normalizePilotRealm(user.realm ?? user.pilotCase);

  return <UsersPanel currentUser={user} initialRealm={initialRealm} />;
}
