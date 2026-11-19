import type {
  SecurityAuditListResponse,
  ShareAuditListResponse,
} from "@/lib/audit-types";

async function parseError(response: Response): Promise<string> {
  const text = await response.text();
  try {
    const payload = JSON.parse(text) as { detail?: unknown };
    if (typeof payload.detail === "string") {
      return payload.detail;
    }
  } catch {
    /* use raw text */
  }
  return text || `Request failed (${response.status})`;
}

export async function fetchAccessAudit(options?: {
  limit?: number;
  offset?: number;
  actorSubHash?: string;
  since?: string;
  until?: string;
}): Promise<SecurityAuditListResponse> {
  const params = new URLSearchParams();
  params.set("limit", String(options?.limit ?? 50));
  params.set("offset", String(options?.offset ?? 0));
  if (options?.actorSubHash) {
    params.set("actor_sub_hash", options.actorSubHash);
  }
  if (options?.since) {
    params.set("since", options.since);
  }
  if (options?.until) {
    params.set("until", options.until);
  }
  const response = await fetch(
    `/api/backend/api/admin/audit/access?${params.toString()}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as SecurityAuditListResponse;
}

export async function fetchSharingAudit(options?: {
  limit?: number;
  requestId?: string;
}): Promise<ShareAuditListResponse> {
  const params = new URLSearchParams();
  params.set("limit", String(options?.limit ?? 100));
  if (options?.requestId) {
    params.set("request_id", options.requestId);
  }
  const response = await fetch(
    `/api/backend/api/sharing/audit?${params.toString()}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as ShareAuditListResponse;
}