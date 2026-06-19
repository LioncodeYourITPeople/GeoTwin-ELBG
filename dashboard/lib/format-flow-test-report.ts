import type { FlowTestReport } from "@/lib/ngsi-types";

export function formatFlowTestReportForCopy(report: FlowTestReport): string {
  const lines = [
    "GeoTwin NGSI-LD Flow Test",
    `Overall: ${report.overall}`,
    `Started: ${report.started_at}`,
    `Finished: ${report.finished_at}`,
    `Entities seeded: ${report.entities_seeded}`,
    `Subscriptions registered: ${report.subscriptions_registered}`,
    "",
    "Steps:",
    ...report.steps.map(
      (step) =>
        `- ${step.step} [${step.status}] ${step.detail}${
          step.duration_ms > 0 ? ` (${step.duration_ms} ms)` : ""
        }`,
    ),
    "",
    "Historization:",
    `- TimescaleDB: ${report.historization.timescale ?? "unknown"}`,
    `- Scorpio PostGIS: ${report.historization.postgis ?? "unknown"}`,
    "",
    "JSON:",
    JSON.stringify(report, null, 2),
  ];

  return lines.join("\n");
}
