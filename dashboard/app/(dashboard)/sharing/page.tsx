import { SharingPanel } from "@/components/sharing/sharing-panel";
import { backendJson } from "@/lib/backend";
import type {
  PlatformStatusResponse,
  ShareGrantListResponse,
  ShareRequestListResponse,
} from "@/lib/sharing-types";
import { getCurrentUser } from "@/lib/session";
import { redirect } from "next/navigation";

export default async function SharingPage() {
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }

  const [requestsRes, grantsRes, platformRes] = await Promise.all([
    backendJson<ShareRequestListResponse>("/api/sharing/requests").catch(() => ({
      requests: [],
      total: 0,
    })),
    backendJson<ShareGrantListResponse>("/api/sharing/grants").catch(() => ({
      grants: [],
      total: 0,
    })),
    backendJson<PlatformStatusResponse>("/api/platform/status").catch(() => null),
  ]);

  return (
    <SharingPanel
      initialRequests={requestsRes.requests}
      initialGrants={grantsRes.grants}
      initialDataspace={platformRes?.dataspace ?? null}
      user={user}
    />
  );
}
