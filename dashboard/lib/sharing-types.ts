import {
  isPilotRealm,
  normalizePilotRealm,
  type PilotRealm,
} from "@/lib/pilots";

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
  edc_agreement_id?: string | null;
  edc_asset_id?: string | null;
  expires_at: string;
  revoked_at: string | null;
  created_at: string;
};

export type DataspaceStatus = {
  mode: string;
  grants_active: number;
  status: string;
  participant_id?: string | null;
  management_configured?: boolean | null;
  detail?: string | null;
  missing?: string[] | null;
};

export type PlatformStatusResponse = {
  dataspace: DataspaceStatus;
};

export type GrantTransferCredentials = {
  grant_id: string;
  dataset_id: string;
  distribution_id: string;
  distribution_url: string;
  transfer_token: string;
  expires_at: string;
  edc_agreement_id?: string | null;
  edc_asset_id?: string | null;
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

/** The other pilot municipality (Nestos ↔ Sandanski). */
export function peerPilot(home: PilotRealm): PilotRealm {
  return home === "nestos" ? "sandanski" : "nestos";
}

export function municipalObservationsDatasetId(pilot: PilotRealm): string {
  return `${pilot}-municipal-observations`;
}

export function homePilotFromUser(user: {
  pilotCase: string | null;
  realm: string | null;
}): PilotRealm {
  return normalizePilotRealm(user.pilotCase ?? user.realm);
}

export function isConsumerGrant(grant: ShareGrant, homePilot: PilotRealm): boolean {
  return normalizePilotRealm(grant.consumer_pilot) === homePilot;
}

export function edcBridgeActive(status: DataspaceStatus | null): boolean {
  return status?.mode === "edc" && status.status !== "misconfigured";
}

export function canReviewShareRequest(
  request: ShareRequest,
  options: {
    homePilot: PilotRealm;
    isAdmin: boolean;
    canDecide: boolean;
  },
): boolean {
  if (!options.canDecide || request.status !== "pending") {
    return false;
  }
  if (options.isAdmin) {
    return true;
  }
  return (
    isPilotRealm(request.provider_pilot) &&
    normalizePilotRealm(request.provider_pilot) === options.homePilot
  );
}
