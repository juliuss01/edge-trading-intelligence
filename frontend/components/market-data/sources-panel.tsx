import type { DataSource, Instrument } from "@/lib/api";

import { SourceChip } from "./source-chip";

export function SourcesPanel({
  sources,
  instruments,
}: {
  sources: DataSource[];
  instruments: Instrument[];
}) {
  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <section aria-labelledby="sources-heading">
        <h2 id="sources-heading" className="text-lg font-semibold">
          Data sources
        </h2>
        <p className="mt-1 text-sm text-muted">
          Each source keeps its own bars. Sources are never mixed.
        </p>
        {sources.length === 0 ? (
          <p className="mt-3 text-sm text-muted">
            None yet. Register one with{" "}
            <code className="text-text">uv run edge-data add-source</code>.
          </p>
        ) : (
          <ul className="mt-3 grid divide-y divide-line rounded-md border border-line bg-ink-1">
            {sources.map((s) => (
              <li key={s.code} className="px-4 py-3 text-sm">
                <div className="flex items-center justify-between gap-3">
                  <SourceChip code={s.code} kind={s.kind} />
                  <span className="text-muted">{s.broker ?? s.kind}</span>
                </div>
                <p className="mt-2 text-muted">
                  Timezone rule <span className="text-text">{s.timezone_rule}</span>,{" "}
                  {s.timezone_verified ? (
                    <span className="text-sage">verified</span>
                  ) : (
                    <span className="text-amber">not yet verified</span>
                  )}
                </p>
                {s.description && <p className="mt-1 text-muted">{s.description}</p>}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section aria-labelledby="instruments-heading">
        <h2 id="instruments-heading" className="text-lg font-semibold">
          Instruments
        </h2>
        <ul className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
          {instruments.map((i) => (
            <li key={i.symbol} className="contents">
              <span className={i.is_primary ? "font-medium" : "text-muted"}>{i.symbol}</span>
              <span className="text-muted">
                {i.name}
                {i.is_primary ? "" : ", secondary"}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
