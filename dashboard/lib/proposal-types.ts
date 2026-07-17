export type ProposalStatus =
  | "pending_review"
  | "under_review"
  | "approved"
  | "adapted"
  | "rejected";

export type ProposalSourceType =
  | "inference_alert"
  | "scenario_run"
  | "sensitivity_study";

export type ProposalTransparency = {
  ai_system_role?: string;
  risk_classification?: string;
  regulation_refs?: string[];
  model_versions?: Record<string, unknown>;
  confidence?: { level?: string; intervals?: unknown[] };
  explainability?: {
    shap_available?: boolean;
    method?: string;
    attributions?: Array<{
      model?: string;
      pilot_case?: string;
      target?: string;
      method?: string;
      base_value?: number | null;
      top_k?: Array<{ name?: string; value?: number | null; shap?: number }>;
      features?: Array<{ name?: string; value?: number | null; shap?: number }>;
    }>;
  };
  disclaimer?: string;
  disclaimer_el?: string;
};

export type Proposal = {
  proposal_id: string;
  source_type: ProposalSourceType | string;
  source_id: string;
  pilot_case: string;
  title: string;
  summary: string;
  status: ProposalStatus | string;
  source_payload: Record<string, unknown>;
  adapted_payload?: Record<string, unknown> | null;
  transparency: ProposalTransparency;
  assigned_to?: string | null;
  created_by?: string | null;
  decided_by?: string | null;
  decided_by_name?: string | null;
  decided_at?: string | null;
  decision_rationale?: string | null;
  created_at: string;
  updated_at?: string | null;
};

export type ProposalComment = {
  comment_id: string;
  proposal_id: string;
  author_sub: string;
  author_name: string;
  body: string;
  created_at: string;
};

export type ProposalDetail = Proposal & {
  comments: ProposalComment[];
};

export type ProposalListResponse = {
  proposals: Proposal[];
};

export type AuditEvent = {
  event_id: string;
  proposal_id: string;
  event_type: string;
  actor_sub?: string | null;
  actor_name?: string | null;
  payload: Record<string, unknown>;
  created_at: string;
};

export type AuditTrailResponse = {
  events: AuditEvent[];
};

export type UserNotification = {
  notification_id: string;
  recipient_sub?: string | null;
  recipient_role?: string | null;
  proposal_id?: string | null;
  notification_type: string;
  title: string;
  body: string;
  read_at?: string | null;
  created_at: string;
};

export type NotificationListResponse = {
  notifications: UserNotification[];
};

export type UnreadCountResponse = {
  count: number;
};

export type SeedProposalsResponse = {
  created: Proposal[];
  skipped_source_ids: string[];
};

export const PROPOSAL_STATUS_LABELS: Record<string, string> = {
  pending_review: "Pending review",
  under_review: "Under review",
  approved: "Approved",
  adapted: "Adapted",
  rejected: "Rejected",
};

export const PROPOSAL_STATUS_TKEYS: Record<string, string> = {
  pending_review: "pending_review",
  under_review: "under_review",
  approved: "approved",
  adapted: "adapted",
  rejected: "rejected",
};

export const SOURCE_TYPE_LABELS: Record<string, string> = {
  inference_alert: "Risk alert",
  scenario_run: "What-if scenario",
  sensitivity_study: "Sensitivity study",
};

export const SOURCE_TYPE_TKEYS: Record<string, string> = {
  inference_alert: "risk_alert",
  scenario_run: "what_if_scenario",
  sensitivity_study: "sensitivity_study",
};

export const EU_AI_ACT_URL =
  "https://artificialintelligenceact.eu/the-act/";
