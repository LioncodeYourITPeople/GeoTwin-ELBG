import { ProposalsPanel } from "@/components/proposals/proposals-panel";
import { backendJson } from "@/lib/backend";
import type { ProposalListResponse } from "@/lib/proposal-types";

type ProposalsSearchParams = {
  status?: string | string[];
  source_type?: string | string[];
  pilot_case?: string | string[];
};

function firstParam(value: string | string[] | undefined): string | undefined {
  if (Array.isArray(value)) return value[0];
  return value;
}

export default async function ProposalsPage({
  searchParams,
}: {
  searchParams: Promise<ProposalsSearchParams>;
}) {
  const params = await searchParams;
  const status = firstParam(params.status);
  const sourceType = firstParam(params.source_type);
  const pilotCase = firstParam(params.pilot_case);

  const query = new URLSearchParams();
  if (status) query.set("status", status);
  if (sourceType) query.set("source_type", sourceType);
  if (pilotCase) query.set("pilot_case", pilotCase);
  const suffix = query.toString() ? `?${query.toString()}` : "";

  const response = await backendJson<ProposalListResponse>(
    `/api/proposals${suffix}`,
  ).catch(() => ({ proposals: [] }));

  return (
    <ProposalsPanel
      initialProposals={response.proposals}
      initialStatus={status ?? "all"}
      initialSourceType={sourceType ?? "all"}
      initialPilotCase={pilotCase ?? "all"}
    />
  );
}
