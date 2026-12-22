import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

const authStatePath = path.join(__dirname, "e2e", ".auth", "demo-user.json");

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: process.env.CI ? "github" : "list",
  globalSetup: "./e2e/global-setup.ts",
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? "http://127.0.0.1:3001",
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "public",
      testMatch: /a11y\.spec\.ts|critical-path\.spec\.ts/,
      grepInvert: /\(auth\)/,
      use: { ...devices["Desktop Chrome"] },
    },
    {
      name: "authenticated",
      testMatch: /a11y\.spec\.ts|critical-path\.spec\.ts/,
      grep: /\(auth\)/,
      use: {
        ...devices["Desktop Chrome"],
        storageState: authStatePath,
      },
    },
    {
      name: "evidence-pack",
      testMatch: /evidence-pack-screenshots\.spec\.ts/,
      use: {
        ...devices["Desktop Chrome"],
        storageState: authStatePath,
      },
    },
  ],
  webServer: process.env.PLAYWRIGHT_BASE_URL
    ? undefined
    : {
        command: "npm run start -- -p 3001",
        url: "http://127.0.0.1:3001",
        // Avoid a stale `next start` from an older .next (missing AI notices, etc.).
        // Set PLAYWRIGHT_REUSE_SERVER=1 to attach to an already-running server.
        reuseExistingServer: process.env.PLAYWRIGHT_REUSE_SERVER === "1",
        timeout: 120_000,
      },
});
