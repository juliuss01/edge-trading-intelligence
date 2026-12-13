"use client";

import { useState } from "react";

import type { Coverage, DataSource, ImportRun, Instrument } from "@/lib/api";
import { useApi } from "@/lib/use-api";

import { ChartPanel } from "./chart-panel";
import { ImportsTable } from "./imports-table";
import { QualityReportPanel } from "./quality-report";
import { SourcesPanel } from "./sources-panel";

export function MarketDataView() {
  const [coverage, reloadCoverage] = useApi<Coverage[]>("/market-data/coverage");
  const [runs, reloadRuns] = useApi<ImportRun[]>("/market-data/imports");
  const [sources] = useApi<DataSource[]>("/data-sources");
  const [instruments] = useApi<Instrument[]>("/instruments");
  const [selectedRun, setSelectedRun] = useState<number | null>(null);

  const firstError = [coverage, runs, sources, instruments].find((s) => s.kind === "error");
  if (firstError?.kind === "error") {
    return (
      <div className="rounded-md border border-amber/50 px-5 py-4">
        <p className="text-amber">{firstError.message}</p>
        <button
          onClick={() => {
            reloadCoverage();
            reloadRuns();
          }}
          className="mt-3 rounded border border-line px-3 py-1 text-sm hover:bg-ink-2"
        >
          Try again
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {coverage.kind === "ok" ? (
        <ChartPanel coverage={coverage.data} />
      ) : (
        <div className="h-[520px] rounded-md border border-line bg-ink-1" aria-busy />
      )}

      <section aria-labelledby="imports-heading" className="min-w-0">
          <div className="flex items-baseline justify-between">
            <h2 id="imports-heading" className="text-lg font-semibold">
              Imports
            </h2>
            <button
              onClick={() => {
                reloadRuns();
                reloadCoverage();
              }}
              className="text-sm text-steel hover:underline"
            >
              Refresh
            </button>
          </div>
          <p className="mt-1 text-sm text-muted">
            Every file imported, newest first. Open one to see its quality report.
          </p>
          <div className="mt-3 rounded-md border border-line bg-ink-1">
            {runs.kind === "ok" ? (
              <ImportsTable runs={runs.data} selectedId={selectedRun} onSelect={setSelectedRun} />
            ) : (
              <p className="px-5 py-8 text-muted">Loading imports…</p>
            )}
          </div>
          {selectedRun !== null && (
            <div className="mt-4">
              <QualityReportPanel
                key={selectedRun}
                runId={selectedRun}
                onClose={() => setSelectedRun(null)}
              />
            </div>
          )}
      </section>

      {sources.kind === "ok" && instruments.kind === "ok" ? (
        <SourcesPanel sources={sources.data} instruments={instruments.data} />
      ) : (
        <p className="text-muted">Loading sources…</p>
      )}
    </div>
  );
}
