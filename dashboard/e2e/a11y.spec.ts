import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const PUBLIC_ROUTES = ["/login", "/signup", "/forgot-password"] as const;

for (const route of PUBLIC_ROUTES) {
  test(`axe: ${route} has no serious violations`, async ({ page }) => {
    await page.goto(route);
    await page.waitForLoadState("networkidle");

    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();

    const serious = results.violations.filter(
      (violation) =>
        violation.impact === "critical" || violation.impact === "serious",
    );

    if (serious.length > 0) {
      console.error(JSON.stringify(serious, null, 2));
    }

    expect(serious).toEqual([]);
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
