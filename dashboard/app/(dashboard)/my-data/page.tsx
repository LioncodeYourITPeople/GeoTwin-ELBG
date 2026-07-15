import { MyDataPanel } from "@/components/privacy/my-data-panel";
import { backendJson } from "@/lib/backend";
import type { DataExportResponse } from "@/lib/my-data-types";
import { getCurrentUser } from "@/lib/session";

export default async function MyDataPage() {
  const user = await getCurrentUser();
  const initialExport = await backendJson<DataExportResponse>("/api/me/data").catch(
    () => null,
  );

  if (!user) {
    return null;
  }

  return <MyDataPanel user={user} initialExport={initialExport} />;
}
