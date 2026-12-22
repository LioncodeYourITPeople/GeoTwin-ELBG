import type { Page } from "@playwright/test";

import type { MunicipalReportList, PlatformAnalytics } from "@/lib/analytics-types";
import type { PlatformHealth } from "@/lib/health-types";

/** Representative admin analytics payload for evidence screenshots (no live Postgres). */
export const EVIDENCE_PLATFORM_ANALYTICS: PlatformAnalytics = {
  profile: "admin",
  allowed_pilot_cases: ["nestos", "sandanski"],
  primary_pilot_case: null,
  window_days: 30,
  summary: {
    total_layers: 12,
    total_historized_observations: 45_200,
    open_datasets: 8,
    live_entities: 1_180,
    ingestion_jobs: 6,
    pipeline_graphs: 4,
    ml_artifacts_ready: 2,
    ml_artifacts_total: 3,
  },
  layers_by_indicator: [
    { name: "PM2.5 composite", value: 4 },
    { name: "NO₂ composite", value: 4 },
  ],
  historized_by_entity_type: [
    { name: "AirQualityObserved", value: 38_000 },
    { name: "WeatherObserved", value: 7_200 },
  ],
  live_by_entity_type: [
    { name: "AirQualityObserved", value: 920 },
    { name: "WeatherObserved", value: 260 },
  ],
  observations_by_day: [
    { name: "2026-12-15", value: 980 },
    { name: "2026-12-16", value: 1_020 },
    { name: "2026-12-17", value: 1_105 },
    { name: "2026-12-18", value: 1_040 },
  ],
  ml_artifacts: [
    { name: "Ready", value: 2 },
    { name: "Pending", value: 1 },
  ],
  data_models: [{ name: "AirQualityObserved", value: 2 }],
  ingestion_schedules: [
    { name: "EEA stations", value: 1 },
    { name: "CAMS forecast", value: 1 },
  ],
  regional_observation_trends: [
    { name: "2026-12-15", region: "nestos", value: 620 },
    { name: "2026-12-15", region: "sandanski", value: 360 },
    { name: "2026-12-16", region: "nestos", value: 640 },
    { name: "2026-12-16", region: "sandanski", value: 380 },
  ],
  regional_comparison: [
    {
      municipality: "Nestos",
      pilot_case: "nestos",
      pm25_avg: 11.8,
      no2_avg: 17.4,
      pm10_avg: 21.2,
      o3_avg: 46.5,
      observations: 28_400,
      raster_layers: 6,
      live_entities: 720,
      vulnerability_avg: null,
    },
    {
      municipality: "Sandanski",
      pilot_case: "sandanski",
      pm25_avg: 13.6,
      no2_avg: 19.1,
      pm10_avg: 23.8,
      o3_avg: 43.2,
      observations: 16_800,
      raster_layers: 6,
      live_entities: 460,
      vulnerability_avg: null,
    },
  ],
  layers_by_pilot_region: [
    { name: "nestos", value: 6 },
    { name: "sandanski", value: 6 },
  ],
  pollutant_kpis: [
    { name: "PM2.5", value: 11.8, metric: "µg/m³" },
    { name: "NO₂", value: 17.4, metric: "µg/m³" },
  ],
  show_platform_operations: true,
};

export const EVIDENCE_PLATFORM_REPORTS: MunicipalReportList = { items: [] };

export const EVIDENCE_PLATFORM_HEALTH: PlatformHealth = {
  checkedAt: new Date().toISOString(),
  overall: "healthy",
  services: [
    {
      id: "database",
      name: "PostgreSQL",
      description: "Primary datastore",
      status: "ok",
      endpoint: "postgresql://localhost:5432/geotwin",
      latencyMs: 8,
    },
    {
      id: "scorpio",
      name: "Scorpio broker",
      description: "NGSI-LD context broker",
      status: "ok",
      endpoint: "http://127.0.0.1:9090",
      latencyMs: 14,
    },
  ],
  sources: [],
};

export function evidenceUsesLiveAnalytics(): boolean {
  return process.env.EVIDENCE_LIVE_ANALYTICS === "1";
}

/** Stub platform APIs when mock auth cannot call a real backend (default for evidence.pack). */
export async function installAnalyticsEvidenceMocks(page: Page): Promise<void> {
  await page.route(/\/api\/backend\/api\/platform\/analytics(\?|$)/, async (route) => {
    if (route.request().method() !== "GET") {
      await route.continue();
      return;
    }
    await route.fulfill({ json: EVIDENCE_PLATFORM_ANALYTICS });
  });

  await page.route(/\/api\/backend\/api\/platform\/reports(\?|$)/, async (route) => {
    if (route.request().method() !== "GET") {
      await route.continue();
      return;
    }
    await route.fulfill({ json: EVIDENCE_PLATFORM_REPORTS });
  });

  await page.route(/\/api\/health(\?|$)/, async (route) => {
    if (route.request().method() !== "GET") {
      await route.continue();
      return;
    }
    await route.fulfill({ json: EVIDENCE_PLATFORM_HEALTH });
  });
}