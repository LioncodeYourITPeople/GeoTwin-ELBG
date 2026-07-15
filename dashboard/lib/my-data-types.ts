export type DataExportResponse = {
  user_sub: string;
  exported_at: string;
  proposals_created: Record<string, unknown>[];
  proposals_decided: Record<string, unknown>[];
  proposals_assigned: Record<string, unknown>[];
  comments: Record<string, unknown>[];
  audit_events: Record<string, unknown>[];
  data_share_requests: Record<string, unknown>[];
  data_share_grants: Record<string, unknown>[];
  data_share_audit_events: Record<string, unknown>[];
};

export type DataDeletionResponse = {
  message: string;
  anonymized_pseudonym: string;
  affected_records: Record<string, number>;
};

export type DataSectionSummary = {
  key: keyof Omit<DataExportResponse, "user_sub" | "exported_at">;
  count: number;
};

export function summarizeExport(data: DataExportResponse): DataSectionSummary[] {
  return [
    { key: "proposals_created", count: data.proposals_created.length },
    { key: "proposals_decided", count: data.proposals_decided.length },
    { key: "proposals_assigned", count: data.proposals_assigned.length },
    { key: "comments", count: data.comments.length },
    { key: "audit_events", count: data.audit_events.length },
    { key: "data_share_requests", count: data.data_share_requests.length },
    { key: "data_share_grants", count: data.data_share_grants.length },
    { key: "data_share_audit_events", count: data.data_share_audit_events.length },
  ];
}
