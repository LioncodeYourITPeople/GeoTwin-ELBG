#!/usr/bin/env node
/**
 * Install Playwright Chromium when missing (e.g. after fresh npm install).
 * Skipped when PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1.
 */

import { execSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

if (process.env.PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD === "1") {
  process.exit(0);
}

let executablePath;
try {
  const { chromium } = await import("@playwright/test");
  executablePath = chromium.executablePath();
} catch {
  executablePath = null;
}

if (executablePath && existsSync(executablePath)) {
  process.exit(0);
}

console.log("Playwright Chromium not found. Running: playwright install chromium");
execSync("npx playwright install chromium", {
  cwd: root,
  stdio: "inherit",
});
