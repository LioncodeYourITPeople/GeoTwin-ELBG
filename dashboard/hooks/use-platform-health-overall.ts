"use client";

import { useCallback, useEffect, useState } from "react";

import type { PlatformHealth } from "@/lib/health-types";
import { isPlatformHealthOverall, type PlatformHealthOverall } from "@/lib/health-nav";

const POLL_MS = 120_000;

export function usePlatformHealthOverall(): PlatformHealthOverall | null {
  const [overall, setOverall] = useState<PlatformHealthOverall | null>(null);

  const refresh = useCallback(async () => {
    try {
      const response = await fetch("/api/health", { cache: "no-store" });
      if (!response.ok) {
        return;
      }
      const payload = (await response.json()) as Pick<PlatformHealth, "overall">;
      if (isPlatformHealthOverall(payload.overall)) {
        setOverall(payload.overall);
      }
    } catch {
      /* sidebar indicator is best-effort */
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
    const interval = window.setInterval(() => {
      void refresh();
    }, POLL_MS);
    return () => window.clearInterval(interval);
  }, [refresh]);

  return overall;
}