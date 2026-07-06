import "server-only";

import { getSession, type SessionData } from "@/lib/session";
import { backendFetchDispatcher, backendFetchWithDispatcher } from "@/lib/backend-http";

export function getBackendUrl(): string {
  return (
    process.env.BACKEND_URL ??
    process.env.NEXT_PUBLIC_BACKEND_URL ??
    "http://localhost:8000"
  ).replace(/\/$/, "");
}

export async function backendFetch(
  path: string,
  init?: RequestInit,
): Promise<Response> {
  const session = await getSession();
  if (!session) {
    throw new Error("Not authenticated");
  }

  const headers = new Headers(init?.headers);
  headers.set("Authorization", `Bearer ${session.accessToken}`);
  if (init?.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  return backendFetchWithDispatcher(`${getBackendUrl()}${path}`, {
    ...init,
    headers,
    cache: "no-store",
    dispatcher: backendFetchDispatcher(path, init?.method ?? "GET"),
  });
}

export async function backendJson<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await backendFetch(path, init);
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Backend request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export async function proxyBackendRequest(
  path: string,
  init?: RequestInit,
): Promise<Response> {
  const session = await getSession();
  if (!session) {
    throw new Error("Not authenticated");
  }

  const headers = new Headers(init?.headers);
  headers.set("Authorization", `Bearer ${session.accessToken}`);

  return backendFetchWithDispatcher(`${getBackendUrl()}${path}`, {
    ...init,
    headers,
    cache: "no-store",
    dispatcher: backendFetchDispatcher(path, init?.method ?? "GET"),
  });
}

export type { SessionData };
