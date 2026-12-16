import { MunicipalPoiPanel } from "@/components/facilities/municipal-poi-panel";
import { userHasMinRole } from "@/lib/api-test-roles";
import { backendJson } from "@/lib/backend";
import type { MunicipalPoiListResponse } from "@/lib/municipal-pois";
import { getCurrentUser } from "@/lib/session";
import { redirect } from "next/navigation";

export default async function FacilitiesPage() {
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }
  if (!userHasMinRole(user.roles, "operator")) {
    redirect("/");
  }

  const list = await backendJson<MunicipalPoiListResponse>("/api/municipal/pois").catch(
    () => ({ items: [], total: 0 }),
  );

  return <MunicipalPoiPanel initialItems={list.items} user={user} />;
}