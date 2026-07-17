import { SharingPanel } from "@/components/sharing/sharing-panel";
import { backendJson } from "@/lib/backend";
import type { ShareGrantListResponse, ShareRequestListResponse } from "@/lib/sharing-types";
import { getCurrentUser } from "@/lib/session";
import { redirect } from "next/navigation";

export default async function SharingPage() {
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }

  const [requestsRes, grantsRes] = await Promise.all([
    backendJson<ShareRequestListResponse>("/api/sharing/requests").catch(() => ({
      requests: [],
      total: 0,
    })),
    backendJson<ShareGrantListResponse>("/api/sharing/grants").catch(() => ({
      grants: [],
      total: 0,
    })),
  ]);

  return (
    <SharingPanel
      initialRequests={requestsRes.requests}
      initialGrants={grantsRes.grants}
      user={user}
    />
  );
}
