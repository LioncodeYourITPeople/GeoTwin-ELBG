import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const withNextIntl = createNextIntlPlugin();

const nextConfig: NextConfig = {
  output: "standalone",
  // Do NOT put maplibre-gl in transpilePackages — Turbopack then rewrites the
  // entire MapLibre graph for every route (including /login), which balloons
  // RAM and can leave "Compiling /login …" stuck. Map pages import it directly.
  // Keep source maps out of public/ (see scripts/copy-maplibre-worker.mjs).
  serverExternalPackages: ["maplibre-gl"],
};

export default withNextIntl(nextConfig);
