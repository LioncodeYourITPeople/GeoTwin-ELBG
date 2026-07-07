import "server-only";

import { Agent, type Dispatcher } from "undici";

/** Node's default undici body timeout (~300s) is too short for ML training jobs. */
const DEFAULT_TIMEOUT_MS = 30_000;
const LONG_RUNNING_TIMEOUT_MS = 60 * 60 * 1000;

const defaultDispatcher: Dispatcher = new Agent({
  connectTimeout: 10_000,
  headersTimeout: DEFAULT_TIMEOUT_MS,
  bodyTimeout: DEFAULT_TIMEOUT_MS,
});

const longRunningDispatcher: Dispatcher = new Agent({
  connectTimeout: 30_000,
  headersTimeout: LONG_RUNNING_TIMEOUT_MS,
  bodyTimeout: LONG_RUNNING_TIMEOUT_MS,
});

const LONG_RUNNING_POST_PREFIXES = ["/api/ml/", "/api/pipelines/backfill"];
const LONG_RUNNING_GET_PREFIXES = ["/api/platform/data-health"];

export function backendFetchDispatcher(path: string, method = "GET"): Dispatcher {
  const normalized = method.toUpperCase();
  if (normalized === "POST") {
    return LONG_RUNNING_POST_PREFIXES.some((prefix) => path.startsWith(prefix))
      ? longRunningDispatcher
      : defaultDispatcher;
  }
  if (LONG_RUNNING_GET_PREFIXES.some((prefix) => path.startsWith(prefix))) {
    return longRunningDispatcher;
  }
  return defaultDispatcher;
}

type BackendFetchInit = RequestInit & { dispatcher?: Dispatcher };

export function backendFetchWithDispatcher(
  url: string,
  init?: BackendFetchInit,
): Promise<Response> {
  return fetch(url, init as RequestInit);
}
