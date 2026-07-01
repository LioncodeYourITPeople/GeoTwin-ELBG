import { ProposalsPanel } from "@/components/proposals/proposals-panel";
import { backendJson } from "@/lib/backend";
import type { ProposalListResponse } from "@/lib/proposal-types";
import { getCurrentUser } from "@/lib/session";

export default async function ProposalsPage() {
  const user = await getCurrentUser();
  const response = await backendJson<ProposalListResponse>("/api/proposals").catch(
    () => ({ proposals: [] }),
  );

  return (
    <ProposalsPanel
      initialProposals={response.proposals}
      userRoles={user?.roles ?? []}
    />
  );
}
