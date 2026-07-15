import { chromium, type FullConfig } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const AUTH_STATE_PATH = path.join(__dirname, ".auth", "demo-user.json");
const DEMO_USERNAME = process.env.A11Y_DEMO_USERNAME ?? "demo";
const DEMO_PASSWORD = process.env.A11Y_DEMO_PASSWORD ?? "demo1234";

export default async function globalSetup(config: FullConfig) {
  const baseURL =
    (config.projects[0]?.use.baseURL as string | undefined) ??
    process.env.PLAYWRIGHT_BASE_URL ??
    "http://127.0.0.1:3001";

  fs.mkdirSync(path.dirname(AUTH_STATE_PATH), { recursive: true });

  const browser = await chromium.launch();
  const context = await browser.newContext({ baseURL });
  const page = await context.newPage();

  await page.goto("/login");
  await page.waitForLoadState("networkidle");

  const loginOk = await page.evaluate(
    async (creds) => {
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
      const payload = (await res.json()) as { ok?: boolean };
      return payload.ok === true;
    },
    { username: DEMO_USERNAME, password: DEMO_PASSWORD },
  );

  if (!loginOk) {
    throw new Error("Demo login did not return ok: true");
  }

  await context.storageState({ path: AUTH_STATE_PATH });
  await browser.close();
}
