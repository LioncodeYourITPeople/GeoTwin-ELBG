import { MyDataPanel } from "@/components/privacy/my-data-panel";
import { backendJson } from "@/lib/backend";
import { getManagedUser } from "@/lib/keycloak";
import type { DataExportResponse } from "@/lib/my-data-types";
import { getCurrentUser } from "@/lib/session";

export default async function MyDataPage() {
  const user = await getCurrentUser();
  if (!user) {
    return null;
  }

  const [initialExport, initialProfile] = await Promise.all([
    backendJson<DataExportResponse>("/api/me/data").catch(() => null),
    user.realm
      ? getManagedUser(user.realm, user.sub)
          .then((profile) => ({
            id: profile.id,
            username: profile.username,
            email: profile.email,
            firstName: profile.firstName,
            lastName: profile.lastName,
            enabled: profile.enabled,
            pilotCase: profile.pilotCase,
            roles: profile.roles,
          }))
          .catch(() => null)
      : Promise.resolve(null),
  ]);

  return (
    <MyDataPanel
      user={user}
      initialExport={initialExport}
      initialProfile={initialProfile}
    />
  );
}
