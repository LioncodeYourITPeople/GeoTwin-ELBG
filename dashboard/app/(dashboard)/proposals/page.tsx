import { ProposalsPanel } from "@/components/proposals/proposals-panel";
import { backendJson } from "@/lib/backend";
import type { ProposalListResponse } from "@/lib/proposal-types";

export default async function ProposalsPage() {
  const response = await backendJson<ProposalListResponse>("/api/proposals").catch(
    () => ({ proposals: [] }),
  );

  return <ProposalsPanel initialProposals={response.proposals} />;
}
