import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

import {
  evidenceUsesLiveAnalytics,
  installAnalyticsEvidenceMocks,
} from "./evidence-analytics-fixtures";

const PACK_ROOT = path.resolve(__dirname, "../../evidence-pack/GeoTwin");
const DATE =
  process.env.EVIDENCE_PACK_DATE ?? new Date().toISOString().slice(0, 10);

const API_BASE = (
  process.env.EVIDENCE_API_BASE_URL ??
  process.env.SMOKE_BASE_URL ??
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

type Shot = {
  wp: string;
  slug: string;
  route: string;
  /** Main content heading once client-side data has loaded. */
  readyHeading?: RegExp;
  /** Playwright test timeout (analytics API can be slow). */
  timeoutMs?: number;
};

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
  {
    wp: "WP5_Interfaces_Pilot",
    slug: "analytics",
    route: "/analytics",
    readyHeading: /key indicators|βασικοί δείκτες|ключови показатели/i,
    timeoutMs: evidenceUsesLiveAnalytics() ? 90_000 : 30_000,
  },
  { wp: "WP5_Interfaces_Pilot", slug: "facilities", route: "/facilities" },
  { wp: "WP5_Interfaces_Pilot", slug: "system_health", route: "/health" },
  { wp: "WP5_Interfaces_Pilot", slug: "user_guides", route: "/help" },
  {
    wp: "WP6_Dissemination_Compliance",
    slug: "my_data",
    route: "/my-data",
    readyHeading: /my data|τα δεδομένα μου|моите данни/i,
  },
  {
    wp: "WP6_Dissemination_Compliance",
    slug: "help_privacy",
    route: "/help/data-and-privacy",
    readyHeading: /data and privacy|δεδομένα και ιδιωτικότητα|данни и поверителност/i,
  },
  {
    wp: "WP6_Dissemination_Compliance",
    slug: "help_ai_transparency",
    route: "/help/ai-transparency",
    readyHeading: /ai transparency|διαφάνεια τεχνητής νοημοσύνης|прозрачност на изкуствения интелект/i,
  },
];

const publicShots: Shot[] = [
  { wp: "WP5_Interfaces_Pilot", slug: "login_public", route: "/login" },
];

async function dismissOverlayBanners(page: import("@playwright/test").Page) {
  const cookieAccept = page.getByRole("button", { name: /^accept$/i });
  if (await cookieAccept.isVisible().catch(() => false)) {
    await cookieAccept.click();
  }
  const aiDismiss = page.getByRole("button", { name: /got it/i });
  if (await aiDismiss.isVisible().catch(() => false)) {
    await aiDismiss.click();
  }
}

async function capture(page: import("@playwright/test").Page, shot: Shot) {
  const { wp, slug, route, readyHeading, timeoutMs } = shot;
  if (slug === "analytics" && !evidenceUsesLiveAnalytics()) {
    await installAnalyticsEvidenceMocks(page);
  }
  await page.goto(route, { waitUntil: "domcontentloaded" });
  if (readyHeading) {
    await expect(
      page.getByRole("heading", { name: readyHeading }).first(),
    ).toBeVisible({ timeout: timeoutMs ?? 30_000 });
    if (slug === "analytics") {
      await page
        .locator(".recharts-surface")
        .first()
        .waitFor({ state: "visible", timeout: 15_000 })
        .catch(() => undefined);
    }
    await page.waitForTimeout(400);
  } else {
    await page.waitForTimeout(800);
  }

  await dismissOverlayBanners(page);
  await expect(page.getByRole("heading", { name: /not found|404/i })).toHaveCount(0);

  const outDir = path.join(PACK_ROOT, wp, "04_Demos_and_Screenshots");
  const file = path.join(
    outDir,
    `GeoTwin_${wp.split("_")[0]}_${slug}_v01_${DATE}.png`,
  );
  await page.screenshot({ path: file, fullPage: true });
}

for (const shot of shots) {
  test(`screenshot ${shot.slug}`, async ({ page }) => {
    if (shot.timeoutMs) {
      test.setTimeout(shot.timeoutMs);
    }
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

test.describe("WP2 OpenAPI (live API)", () => {
  test.use({
    storageState: { cookies: [], origins: [] },
    viewport: { width: 1280, height: 900 },
  });

  test("screenshot openapi docs", async ({ page, request }) => {
    let probe;
    try {
      probe = await request.get(`${API_BASE}/openapi.json`, {
        timeout: 10_000,
        failOnStatusCode: false,
      });
    } catch {
      test.skip(true, `GeoTwin API not reachable at ${API_BASE}`);
      return;
    }
    if (!probe.ok()) {
      test.skip(
        true,
        `GeoTwin API not reachable at ${API_BASE} (GET /openapi.json → ${probe.status()})`,
      );
      return;
    }

    const wp = "WP2_Requirements_Architecture";
    const outDir = path.join(PACK_ROOT, wp, "04_Demos_and_Screenshots");
    fs.mkdirSync(outDir, { recursive: true });

    await page.goto(`${API_BASE}/docs`);
    await expect(page.getByRole("heading", { name: /GeoTwin API/i })).toBeVisible({
      timeout: 30_000,
    });
    await page.locator(".swagger-ui").first().waitFor({ state: "visible" });
    await page.evaluate(() => window.scrollTo(0, 0));

    const png = path.join(outDir, `GeoTwin_WP2_openapi_v01_${DATE}.png`);
    // Viewport only — fullPage would include every operation (huge PNG).
    await page.screenshot({ path: png, fullPage: false });

    const skipNote = path.join(
      outDir,
      `GeoTwin_WP2_openapi_SKIP_v01_${DATE}.md`,
    );
    if (fs.existsSync(skipNote)) {
      fs.unlinkSync(skipNote);
    }
  });
});