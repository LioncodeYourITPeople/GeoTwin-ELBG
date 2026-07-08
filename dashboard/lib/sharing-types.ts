export type ShareRequest = {
  request_id: string;
  dataset_id: string;
  provider_pilot: string;
  consumer_pilot: string;
  requested_by: string;
  requested_by_name: string;
  purpose: string;
  status: string;
  policy_id: string;
  odrl_offer: Record<string, unknown>;
  decided_by: string | null;
  decided_by_name: string | null;
  decided_at: string | null;
  decision_rationale: string | null;
  created_at: string;
  updated_at: string;
};

export type ShareRequestListResponse = {
  requests: ShareRequest[];
  total: number;
};

export type ShareGrant = {
  grant_id: string;
  request_id: string;
  dataset_id: string;
  provider_pilot: string;
  consumer_pilot: string;
  granted_to_roles: string[];
  granted_to_sub: string | null;
  expires_at: string;
  revoked_at: string | null;
  created_at: string;
};

export type ShareGrantListResponse = {
  grants: ShareGrant[];
  total: number;
};

export const SHARE_STATUS_LABELS: Record<string, string> = {
  pending: "Pending",
  approved: "Approved",
  rejected: "Rejected",
  revoked: "Revoked",
};
