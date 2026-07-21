import { test, expect } from "@playwright/test";

/**
 * Critical-path dashboard journeys for Nestos/Sandanski pilot validation.
 * Uses storageState from global-setup (Keycloak demo user, or PLAYWRIGHT_MOCK_AUTH=1).
 */

test("login page is reachable (public)", async ({ page }) => {
  await page.goto("/login");
  await page.waitForLoadState("domcontentloaded");
  await expect(page.locator("#login-username")).toBeVisible();
  await expect(page.locator("#login-password")).toBeVisible();
});

test("map page loads environmental layers heading (auth)", async ({ page }) => {
  await page.goto("/map");
  await page.waitForLoadState("domcontentloaded");
  await expect(
    page.getByRole("heading", {
      name: /environmental layers|περιβαλλοντικά επίπεδα/i,
    }),
  ).toBeVisible({ timeout: 30_000 });
});

test("catalog page lists open data heading (auth)", async ({ page }) => {
  await page.goto("/catalog");
  await page.waitForLoadState("domcontentloaded");
  await expect(
    page.getByRole("heading", {
      name: /open data catalog|κατάλογος ανοιχτών δεδομένων/i,
    }),
  ).toBeVisible({ timeout: 30_000 });
});

test("scenarios page loads policy explorer (auth)", async ({ page }) => {
  await page.goto("/scenarios");
  await page.waitForLoadState("domcontentloaded");
  await expect(
    page.getByRole("heading", {
      name: /policy scenario explorer|εξερεύνηση σεναρίων/i,
    }),
  ).toBeVisible({ timeout: 30_000 });
});

test("sharing page loads data sharing (auth)", async ({ page }) => {
  await page.goto("/sharing");
  await page.waitForLoadState("domcontentloaded");
  await expect(
    page.getByRole("heading", {
      name: /data sharing|διαμοιρασμός δεδομένων/i,
    }),
  ).toBeVisible({ timeout: 30_000 });
});

test("health page shows system health (auth)", async ({ page }) => {
  await page.goto("/health");
  await page.waitForLoadState("domcontentloaded");
  await expect(
    page.getByRole("heading", {
      name: /system health|κατάσταση συστήματος/i,
    }),
  ).toBeVisible({ timeout: 30_000 });
});

test("ml page loads machine learning heading (auth)", async ({ page }) => {
  await page.goto("/ml");
  await page.waitForLoadState("domcontentloaded");
  await expect(
    page.getByRole("heading", {
      name: /machine learning|μηχανική μάθηση/i,
    }),
  ).toBeVisible({ timeout: 30_000 });
});
