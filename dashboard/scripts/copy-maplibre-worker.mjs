import { copyFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const dist = join(root, "node_modules", "maplibre-gl", "dist");
const target = join(root, "public");

mkdirSync(target, { recursive: true });

// Workers only — never copy *.map into public/ (Turbopack indexes public and
// multi‑MB source maps inflate the .next/dev cache).
for (const name of [
  "maplibre-gl-csp-worker.js",
  "maplibre-gl-csp-worker-dev.js",
]) {
  copyFileSync(join(dist, name), join(target, name));
}
