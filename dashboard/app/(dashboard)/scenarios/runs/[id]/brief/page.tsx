import Link from "next/link";
import { notFound } from "next/navigation";

import { PrintBriefButton } from "@/components/scenarios/print-brief-button";
import { ScenarioImpactCharts } from "@/components/scenarios/scenario-impact-charts";
import { Button } from "@/components/ui/button";
import { backendJson } from "@/lib/backend";
import type { ScenarioRunDetail } from "@/lib/scenario-types";
import { exportRunUrl } from "@/lib/scenarios";
import { formatDelta, formatTimestamp, statusBadgeClass } from "@/lib/scenario-utils";

type BriefPageProps = {
  params: Promise<{ id: string }>;
};

export default async function ScenarioBriefPage({ params }: BriefPageProps) {
  const { id } = await params;
  const run = await backendJson<ScenarioRunDetail>(
    `/api/ml/scenarios/runs/${encodeURIComponent(id)}`,
  ).catch(() => null);

  if (!run) {
    notFound();
  }

  const definition = run.scenario_definition as {
    description?: string;
    interventions?: Array<{ type: string; params?: Record<string, unknown> }>;
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-6 print:p-4">
      <style>{`
        @media print {
          .no-print { display: none !important; }
          body { background: white; }
        }
      `}</style>

      <div className="no-print flex flex-wrap gap-2">
        <Button type="button" variant="outline" asChild>
          <Link href="/scenarios">← Back to scenarios</Link>
        </Button>
        <PrintBriefButton />
        <Button type="button" variant="outline" asChild>
          <a href={exportRunUrl(run.run_id, "csv")}>Download CSV</a>
        </Button>
      </div>

      <header className="space-y-2 border-b border-border pb-4">
        <p className="text-sm text-muted-foreground">What-if decision brief</p>
        <h1 className="text-2xl font-semibold">{run.scenario_name}</h1>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className={statusBadgeClass(run.status)}>{run.status}</span>
          <span className="font-mono text-xs text-muted-foreground">{run.run_id}</span>
          <span className="text-muted-foreground">{formatTimestamp(run.started_at)}</span>
        </div>
        {definition.description ? (
          <p className="text-sm leading-relaxed">{definition.description}</p>
        ) : null}
      </header>

      <section className="space-y-2">
        <h2 className="text-lg font-medium">Interventions</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm">
          {(definition.interventions ?? []).map((item, index) => (
            <li key={`${item.type}-${index}`}>
              <strong>{item.type}</strong>{" "}
              <span className="font-mono text-xs">
                {JSON.stringify(item.params ?? {})}
              </span>
            </li>
          ))}
        </ul>
      </section>

      {run.warnings.length > 0 ? (
        <section className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm">
          <strong>Warnings:</strong> {run.warnings.join(" ")}
        </section>
      ) : null}

      <section className="space-y-3">
        <h2 className="text-lg font-medium">Impact summary</h2>
        <div className="overflow-x-auto rounded-lg border border-border/70">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                <th className="px-3 py-2">Pilot</th>
                <th className="px-3 py-2">Horizon</th>
                <th className="px-3 py-2">Baseline PM2.5</th>
                <th className="px-3 py-2">Scenario PM2.5</th>
                <th className="px-3 py-2">Δ PM2.5</th>
                <th className="px-3 py-2">Δ NO2</th>
                <th className="px-3 py-2">Trend</th>
              </tr>
            </thead>
            <tbody>
              {run.impacts.map((impact) => (
                <tr
                  key={`${impact.pilot_case}-${impact.horizon_hours}`}
                  className="border-t border-border/50"
                >
                  <td className="px-3 py-2">{impact.pilot_case}</td>
                  <td className="px-3 py-2">{impact.horizon_hours}h</td>
                  <td className="px-3 py-2 font-mono text-xs">{impact.baseline_pm25.toFixed(2)}</td>
                  <td className="px-3 py-2 font-mono text-xs">{impact.scenario_pm25.toFixed(2)}</td>
                  <td className="px-3 py-2 font-mono text-xs">{formatDelta(impact.delta_pm25)}</td>
                  <td className="px-3 py-2 font-mono text-xs">{formatDelta(impact.delta_no2)}</td>
                  <td className="px-3 py-2 capitalize">{impact.trend}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="space-y-3 break-inside-avoid">
        <h2 className="text-lg font-medium">Charts</h2>
        <ScenarioImpactCharts impacts={run.impacts} compact />
      </section>

      <footer className="border-t border-border pt-4 text-xs text-muted-foreground">
        Statistical estimates from Service 1 models (LSTM + risk scoring) — not
        physics-based simulations. Generated by GeoTwin policy scenario explorer.
      </footer>
    </div>
  );
}
