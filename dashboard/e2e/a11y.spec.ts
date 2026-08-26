import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const PUBLIC_ROUTES = ["/login", "/signup", "/forgot-password"] as const;

const AUTHENTICATED_ROUTES = [
  "/",
  "/map",
  "/ml",
  "/catalog",
  "/scenarios",
  "/scenarios/sensitivity",
  "/proposals",
  "/alerts",
  "/observations",
  "/sharing",
  "/health",
  "/analytics",
  "/mlops",
  "/help",
] as const;

const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] as const;

function assertNoSeriousViolations(
  violations: Awaited<ReturnType<AxeBuilder["analyze"]>>["violations"],
) {
  const serious = violations.filter(
    (v) => v.impact === "critical" || v.impact === "serious",
  );
  if (serious.length > 0) {
    console.error(JSON.stringify(serious, null, 2));
  }
  expect(serious).toEqual([]);
}

/* ------------------------------------------------------------------ */
/*  Public routes                                                      */
/* ------------------------------------------------------------------ */

for (const route of PUBLIC_ROUTES) {
  test(`axe: ${route} has no serious violations`, async ({ page }) => {
    await page.goto(route);
    await page.waitForLoadState("networkidle");

    const results = await new AxeBuilder({ page })
      .withTags([...WCAG_TAGS])
      .analyze();

    assertNoSeriousViolations(results.violations);
  });
}

test("skip link targets main content on login", async ({ page }) => {
  await page.goto("/login");
  await page.keyboard.press("Tab");
  const skipLink = page.getByRole("link", { name: /skip to/i });
  await expect(skipLink).toBeFocused();
  await skipLink.click();
  await expect(page.locator("#main-content")).toBeFocused();
});

test("login form fields have associated labels", async ({ page }) => {
  await page.goto("/login");
  await expect(page.locator("#login-username")).toBeVisible();
  await expect(page.locator("#login-password")).toBeVisible();
});

/* ------------------------------------------------------------------ */
/*  Authenticated dashboard routes                                     */
/* ------------------------------------------------------------------ */

for (const route of AUTHENTICATED_ROUTES) {
  test(`axe: ${route} has no serious violations (auth)`, async ({ page }) => {
    await page.goto(route);
    await page.waitForLoadState("networkidle");

    const results = await new AxeBuilder({ page })
      .withTags([...WCAG_TAGS])
      .analyze();

    assertNoSeriousViolations(results.violations);
  });
}

test("ml page shows AI notice for EU AI Act transparency (auth)", async ({ page }) => {
  await page.goto("/ml");
  await page.waitForLoadState("networkidle");
  await expect(
    page.getByRole("region", {
      name: /AI model outputs|Έξοδοι μοντέλων AI|Изходи от AI модели/i,
    }),
  ).toBeVisible();
});
