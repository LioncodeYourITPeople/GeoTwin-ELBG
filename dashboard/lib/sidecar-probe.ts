import "server-only";

const PROBE_TIMEOUT_MS = 1_500;

export function dataModellerUrl(): string {
  return (
    process.env.NEXT_PUBLIC_DATA_MODELLER_URL ?? "http://localhost:5001"
  ).replace(/\/$/, "");
}

export function dataModellerSandanskiUrl(): string {
  return (
    process.env.NEXT_PUBLIC_DATA_MODELLER_SANDANSKI_URL ??
    "http://localhost:5002"
  ).replace(/\/$/, "");
}

export function participateUrl(): string {
  return (
    process.env.NEXT_PUBLIC_PARTICIPATE_URL ?? "http://localhost:5010"
  ).replace(/\/$/, "");
}

export function vulensUrl(): string {
  return (
    process.env.NEXT_PUBLIC_VULENS_URL ?? "http://localhost:5020"
  ).replace(/\/$/, "");
}

/** True when the sidecar answers. A redirect still counts as up. */
export async function probeHttp(url: string): Promise<boolean> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), PROBE_TIMEOUT_MS);
  try {
    const response = await fetch(url, {
      method: "GET",
      cache: "no-store",
      redirect: "manual",
      signal: controller.signal,
    });
    return response.status < 500;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

export async function hiddenSidecarHrefs(): Promise<string[]> {
  const [modellerNestosUp, modellerSandanskiUp, participateUp, vulensUp] =
    await Promise.all([
      probeHttp(dataModellerUrl()),
      probeHttp(dataModellerSandanskiUrl()),
      probeHttp(participateUrl()),
      probeHttp(`${vulensUrl()}/v2/health/ready`),
    ]);
  const hidden: string[] = [];
  if (!modellerNestosUp && !modellerSandanskiUp) hidden.push("/data-modeller");
  if (!participateUp) hidden.push("/participate");
  if (!vulensUp) hidden.push("/vulens");
  return hidden;
}
