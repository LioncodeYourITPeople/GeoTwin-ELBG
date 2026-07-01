import { notFound } from "next/navigation";

import { ProposalReviewPanel } from "@/components/proposals/proposal-review-panel";
import { backendJson } from "@/lib/backend";
import type { AuditTrailResponse, ProposalDetail } from "@/lib/proposal-types";
import { getCurrentUser } from "@/lib/session";

type PageProps = {
  params: Promise<{ id: string }>;
};

export default async function ProposalDetailPage({ params }: PageProps) {
  const { id } = await params;
  const user = await getCurrentUser();

  const [proposal, audit] = await Promise.all([
    backendJson<ProposalDetail>(`/api/proposals/${encodeURIComponent(id)}`).catch(
      () => null,
    ),
    backendJson<AuditTrailResponse>(
      `/api/proposals/${encodeURIComponent(id)}/audit`,
    ).catch(() => ({ events: [] })),
  ]);

  if (!proposal) {
    notFound();
  }

  return (
    <ProposalReviewPanel
      initialProposal={proposal}
      initialAudit={audit.events}
      userRoles={user?.roles ?? []}
      userSub={user?.sub ?? ""}
    />
  );
}
