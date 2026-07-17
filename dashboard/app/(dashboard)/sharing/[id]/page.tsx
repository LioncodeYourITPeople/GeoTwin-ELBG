import { notFound, redirect } from "next/navigation";

import { SharingReviewPanel } from "@/components/sharing/sharing-review-panel";
import { backendJson } from "@/lib/backend";
import type { ShareRequest } from "@/lib/sharing-types";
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

  const request = await backendJson<ShareRequest>(
    `/api/sharing/requests/${encodeURIComponent(id)}`,
  ).catch(() => null);

  if (!request) {
    notFound();
  }

  return <SharingReviewPanel request={request} user={user} />;
}
