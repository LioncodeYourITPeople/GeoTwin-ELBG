export type SecurityAuditEvent = {
  event_id: string;
  method: string;
  path: string;
  status_code: number;
  duration_ms: number;
  actor_sub_hash: string | null;
  pilot_scope: string | null;
  client_ip_hash: string | null;
  resource_id: string | null;
  created_at: string;
};

export type SecurityAuditListResponse = {
  total: number;
  items: SecurityAuditEvent[];
};

export type ShareAuditEvent = {
  event_id: string;
  request_id: string | null;
  grant_id: string | null;
  event_type: string;
  actor_sub: string | null;
  actor_name: string | null;
  payload: Record<string, unknown>;
  created_at: string;
};

export type ShareAuditListResponse = {
  events: ShareAuditEvent[];
  total: number;
};