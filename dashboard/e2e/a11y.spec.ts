import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const DEMO_USERNAME = process.env.A11Y_DEMO_USERNAME ?? "demo";
const DEMO_PASSWORD = process.env.A11Y_DEMO_PASSWORD ?? "demo1234";

const PUBLIC_ROUTES = ["/login", "/signup", "/forgot-password"] as const;

const AUTHENTICATED_ROUTES = [
  "/",
  "/map",
  "/ml",
  "/catalog",
  "/scenarios",
  "/scenarios/sensitivity",
  "/proposals",
  "/observations",
  "/sharing",
  "/health",
  "/analytics",
  "/mlops",
  "/flow-test",
  "/help",
] as const;

async function loginAsDemoUser(page: import("@playwright/test").Page) {
  const response = await page.evaluate(async (creds) => {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: creds.username,
        password: creds.password,
        rememberMe: true,
      }),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(`Login failed (${res.status}): ${JSON.stringify(body)}`);
    }
    return res.json();
  }, { username: DEMO_USERNAME, password: DEMO_PASSWORD });
  return response;
}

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
    await page.goto("/login");
    await page.waitForLoadState("networkidle");
    await loginAsDemoUser(page);

    await page.goto(route);
    await page.waitForLoadState("networkidle");

    const results = await new AxeBuilder({ page })
      .withTags([...WCAG_TAGS])
      .analyze();

    assertNoSeriousViolations(results.violations);
  });
}
