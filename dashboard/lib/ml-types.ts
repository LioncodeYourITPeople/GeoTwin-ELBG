export type MlJobInfo = {
  id: string;
  name: string;
  description: string;
  method: string;
  path: string;
};

export type MlJobListResponse = {
  jobs: MlJobInfo[];
};

export type ArtifactStatusResponse = {
  path: string;
  exists: boolean;
  data?: Record<string, unknown> | null;
};

export type MlArtifactStatus = {
  id: "dataset" | "lstm" | "random-forest";
  label: string;
  description: string;
  status: ArtifactStatusResponse;
  /** True when the status endpoint could not be loaded (vs artifact genuinely missing). */
  fetchFailed?: boolean;
};

export type MlJobResult = {
  status: number;
  statusText: string;
  durationMs: number;
  body: string;
  contentType: string | null;
};

export type MlJobAction = {
  id: string;
  label: string;
  tKey?: string;
  description?: string;
  tDescKey?: string;
  method: "GET" | "POST";
  path: string;
  body?: string;
  minRole: "authenticated" | "admin";
  slow?: boolean;
};

export type MlJobSection = {
  id: string;
  title: string;
  tKey?: string;
  description?: string;
  tDescKey?: string;
  actions: MlJobAction[];
};
