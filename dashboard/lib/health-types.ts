export type ServiceStatus = "ok" | "unavailable" | "not_configured";

export type ServiceCheck = {
  id: string;
  name: string;
  description: string;
  status: ServiceStatus;
  endpoint: string;
  latencyMs: number | null;
  message?: string;
};

export type PlatformHealth = {
  checkedAt: string;
  overall: "healthy" | "degraded" | "unhealthy";
  services: ServiceCheck[];
  sources: ServiceCheck[];
};
