import { notFound, redirect } from "next/navigation";

import { SharingReviewPanel } from "@/components/sharing/sharing-review-panel";
import { backendJson } from "@/lib/backend";
import type { PlatformStatusResponse, ShareRequest } from "@/lib/sharing-types";
import { getCurrentUser } from "@/lib/session";

type PageProps = {
  params: Promise<{ id: string }>;
};

export default async function SharingReviewPage({ params }: PageProps) {
  const { id } = await params;
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }

  const [request, platformRes] = await Promise.all([
    backendJson<ShareRequest>(`/api/sharing/requests/${encodeURIComponent(id)}`).catch(
      () => null,
    ),
    backendJson<PlatformStatusResponse>("/api/platform/status").catch(() => null),
  ]);

  if (!request) {
    notFound();
  }

  return (
    <SharingReviewPanel
      request={request}
      initialDataspace={platformRes?.dataspace ?? null}
      user={user}
    />
  );
}
