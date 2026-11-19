import type { PlatformHealth } from "@/lib/health-types";

export type PlatformHealthOverall = PlatformHealth["overall"];

export const HEALTH_NAV_DOT_CLASS: Record<PlatformHealthOverall, string> = {
  healthy: "bg-emerald-500 shadow-[0_0_0_2px] shadow-emerald-500/30",
  degraded: "bg-amber-500 shadow-[0_0_0_2px] shadow-amber-500/30",
  unhealthy: "bg-destructive shadow-[0_0_0_2px] shadow-destructive/30",
};

export function isPlatformHealthOverall(value: unknown): value is PlatformHealthOverall {
  return value === "healthy" || value === "degraded" || value === "unhealthy";
}