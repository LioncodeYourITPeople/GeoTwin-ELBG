export type PreflightCheckStatus = "ok" | "failed" | "not_configured";

export type PreflightCheck = {
  id: string;
  label: string;
  status: PreflightCheckStatus;
  detail: string | null;
};

export type PreflightReport = {
  checked_at: string;
  checks: PreflightCheck[];
};

export async function fetchPreflight(): Promise<PreflightReport> {
  const response = await fetch("/api/backend/api/platform/preflight", {
    cache: "no-store",
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Preflight failed (${response.status})`);
  }
  return (await response.json()) as PreflightReport;
}