import type { FlowTestReport, HistorizationStatus } from "@/lib/ngsi-types";

export type SeedEntitiesResponse = {
  seeded: number;
  entity_ids: string[];
};

export type SubscriptionSetupResponse = {
  registered: number;
  callback_url: string;
};

export type JobEnqueueResponse = {
  job_id: number;
  task: string;
  action: string;
};

export async function fetchHistorizationStatus(): Promise<HistorizationStatus> {
  const response = await fetch("/api/backend/api/ngsi-ld/historization", {
    cache: "no-store",
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Historization status failed (${response.status})`);
  }
  return (await response.json()) as HistorizationStatus;
}

export type SeedSyntheticResponse = {
  seeded: number;
  entity_ids: string[];
  skipped: number;
  warnings: string[];
};

export async function seedSyntheticFromDataModeller(
  body: {
    reference_names?: string[] | null;
    records_per_schema?: number;
    pilot_case?: "nestos" | "sandanski" | null;
  } = {},
): Promise<SeedSyntheticResponse> {
  const response = await fetch("/api/backend/api/ngsi-ld/seed/synthetic", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Synthetic seed failed (${response.status})`);
  }
  return (await response.json()) as SeedSyntheticResponse;
}

export async function seedDemoEntities(): Promise<SeedEntitiesResponse> {
  const response = await fetch("/api/backend/api/ngsi-ld/seed", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Seed failed (${response.status})`);
  }
  return (await response.json()) as SeedEntitiesResponse;
}

export async function registerGeotwinSubscriptions(): Promise<SubscriptionSetupResponse> {
  const response = await fetch("/api/backend/api/ngsi-ld/subscriptions/geotwin", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Subscription setup failed (${response.status})`);
  }
  return (await response.json()) as SubscriptionSetupResponse;
}

export async function enqueueFlowTest(): Promise<JobEnqueueResponse> {
  const response = await fetch("/api/backend/api/ngsi-ld/flow-test", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Flow test failed (${response.status})`);
  }
  return (await response.json()) as JobEnqueueResponse;
}

export type { FlowTestReport };