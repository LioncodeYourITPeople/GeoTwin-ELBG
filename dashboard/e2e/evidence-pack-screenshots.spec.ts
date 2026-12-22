import { test } from "@playwright/test";
import path from "node:path";

const PACK_ROOT = path.resolve(__dirname, "../../evidence-pack/GeoTwin");
const DATE = "2026-12-22";

type Shot = { wp: string; slug: string; route: string };

const shots: Shot[] = [
  { wp: "WP3_Data_Interoperability", slug: "catalog", route: "/catalog" },
  { wp: "WP3_Data_Interoperability", slug: "observations", route: "/observations" },
  { wp: "WP3_Data_Interoperability", slug: "data_modeller", route: "/data-modeller" },
  { wp: "WP3_Data_Interoperability", slug: "sharing", route: "/sharing" },
  { wp: "WP4_AI_Models_Services", slug: "ml_jobs", route: "/ml" },
  { wp: "WP4_AI_Models_Services", slug: "mlops", route: "/mlops" },
  { wp: "WP4_AI_Models_Services", slug: "alerts", route: "/alerts" },
  { wp: "WP4_AI_Models_Services", slug: "scenarios", route: "/scenarios" },
  {
    wp: "WP4_AI_Models_Services",
    slug: "sensitivity",
    route: "/scenarios/sensitivity",
  },
  { wp: "WP4_AI_Models_Services", slug: "proposals", route: "/proposals" },
  { wp: "WP5_Interfaces_Pilot", slug: "home", route: "/" },
  { wp: "WP5_Interfaces_Pilot", slug: "layers_map", route: "/map" },
  { wp: "WP5_Interfaces_Pilot", slug: "analytics", route: "/analytics" },
  { wp: "WP5_Interfaces_Pilot", slug: "facilities", route: "/facilities" },
  { wp: "WP5_Interfaces_Pilot", slug: "system_health", route: "/health" },
  { wp: "WP5_Interfaces_Pilot", slug: "user_guides", route: "/help" },
  { wp: "WP6_Dissemination_Compliance", slug: "my_data", route: "/my-data" },
  { wp: "WP6_Dissemination_Compliance", slug: "help_privacy", route: "/help/en/data-and-privacy" },
  {
    wp: "WP6_Dissemination_Compliance",
    slug: "help_ai_transparency",
    route: "/help/en/ai-transparency",
  },
];

const publicShots: Shot[] = [
  { wp: "WP5_Interfaces_Pilot", slug: "login_public", route: "/login" },
];

async function capture(page: import("@playwright/test").Page, { wp, slug, route }: Shot) {
  await page.goto(route);
  await page.waitForLoadState("domcontentloaded");
  await page.waitForTimeout(800);
  const outDir = path.join(PACK_ROOT, wp, "04_Demos_and_Screenshots");
  const file = path.join(
    outDir,
    `GeoTwin_${wp.split("_")[0]}_${slug}_v01_${DATE}.png`,
  );
  await page.screenshot({ path: file, fullPage: true });
}

for (const shot of shots) {
  test(`screenshot ${shot.slug}`, async ({ page }) => {
    await capture(page, shot);
  });
}

test.describe("public routes", () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  for (const shot of publicShots) {
    test(`screenshot ${shot.slug}`, async ({ page }) => {
      await capture(page, shot);
    });
  }
});