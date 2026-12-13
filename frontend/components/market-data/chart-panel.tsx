"use client";

import { useMemo, useState } from "react";

import { type Bar, type Coverage, fmtInt, fmtUtc } from "@/lib/api";
import { useApi } from "@/lib/use-api";

import { PriceChart } from "./price-chart";
import { SourceChip } from "./source-chip";

const PRIMARY = ["US500", "USTEC", "US30"];
const TIMEFRAME_ORDER = ["M5", "M15", "M30", "H1", "H4", "D1"];
const PREFERRED_TIMEFRAMES = ["M15", "H1", "M30", "M5", "H4", "D1"];
const CHART_BARS = 2000;

type Selection = { instrument: string; source?: string; timeframe?: string };

/** Pick a valid source and timeframe for an instrument, preferring real data and M15. */
function resolve(coverage: Coverage[], sel: Selection) {
  const forInstrument = coverage.filter((c) => c.instrument === sel.instrument);
  const sources = [...new Map(forInstrument.map((c) => [c.source, c])).values()].sort(
    (a, b) => Number(a.source_kind === "synthetic") - Number(b.source_kind === "synthetic"),
  );
  const source = sources.find((s) => s.source === sel.source)?.source ?? sources[0]?.source;
  const rows = forInstrument.filter((c) => c.source === source);
  const timeframes = TIMEFRAME_ORDER.filter((tf) => rows.some((r) => r.timeframe === tf));
  const timeframe =
    timeframes.find((tf) => tf === sel.timeframe) ??
    PREFERRED_TIMEFRAMES.find((tf) => timeframes.includes(tf));
  const current = rows.find((r) => r.timeframe === timeframe);
  return { sources, source, timeframes, timeframe, current };
}

export function ChartPanel({ coverage }: { coverage: Coverage[] }) {
  const instruments = useMemo(() => {
    const withData = new Set(coverage.map((c) => c.instrument));
    return [...PRIMARY, ...[...withData].filter((s) => !PRIMARY.includes(s))].map((symbol) => ({
      symbol,
      hasData: withData.has(symbol),
    }));
  }, [coverage]);

  const [sel, setSel] = useState<Selection>(() => ({
    instrument: instruments.find((i) => i.hasData)?.symbol ?? "US500",
  }));
  const { sources, source, timeframes, timeframe, current } = resolve(coverage, sel);

  const barsPath =
    source && timeframe
      ? `/market-data/bars?${new URLSearchParams({
          instrument: sel.instrument,
          source,
          timeframe,
          limit: String(CHART_BARS),
          latest: "true",
        })}`
      : null;
  const [bars] = useApi<Bar[]>(barsPath);
  const synthetic = current?.source_kind === "synthetic";

  return (
    <section aria-labelledby="chart-heading" className="rounded-md border border-line bg-ink-1">
      <h2 id="chart-heading" className="sr-only">
        Price chart
      </h2>

      <div className="flex flex-wrap items-end gap-x-6 gap-y-3 border-b border-line px-5 py-4">
        <div role="tablist" aria-label="Instrument" className="flex gap-1">
          {instruments.map((i) => (
            <button
              key={i.symbol}
              role="tab"
              aria-selected={i.symbol === sel.instrument}
              onClick={() => setSel({ instrument: i.symbol })}
              className={`rounded px-3 py-1.5 text-lg font-semibold ${
                i.symbol === sel.instrument
                  ? "bg-ink-2 text-text"
                  : i.hasData
                    ? "text-muted hover:text-text"
                    : "text-muted/50 hover:text-muted"
              }`}
              title={i.hasData ? undefined : "No data imported yet"}
            >
              {i.symbol}
            </button>
          ))}
        </div>

        {sources.length > 0 && (
          <label className="flex flex-col gap-1 text-sm text-muted">
            Source
            <select
              value={source}
              onChange={(e) => setSel({ ...sel, source: e.target.value })}
              className="rounded border border-line bg-ink-0 px-2 py-1.5 text-text"
            >
              {sources.map((s) => (
                <option key={s.source} value={s.source}>
                  {s.source}
                  {s.source_kind === "synthetic" ? " (synthetic)" : ""}
                </option>
              ))}
            </select>
          </label>
        )}

        {timeframes.length > 0 && (
          <div role="radiogroup" aria-label="Timeframe" className="flex gap-1">
            {timeframes.map((tf) => (
              <button
                key={tf}
                role="radio"
                aria-checked={tf === timeframe}
                onClick={() => setSel({ ...sel, source, timeframe: tf })}
                className={`rounded border px-2.5 py-1 text-sm ${
                  tf === timeframe
                    ? "border-steel text-text"
                    : "border-line text-muted hover:text-text"
                }`}
              >
                {tf}
              </button>
            ))}
          </div>
        )}
      </div>

      {current ? (
        <>
          {synthetic && (
            <p className="hatch-synthetic border-b border-amber/50 px-5 py-2 text-sm">
              Synthetic data: computer-generated for testing the pipeline. These are not market
              prices.
            </p>
          )}
          <dl className="flex flex-wrap gap-x-12 gap-y-3 px-5 pt-4 text-sm">
            <div>
              <dt className="text-muted">Source</dt>
              <dd className="mt-0.5">
                <SourceChip code={current.source} kind={current.source_kind} />
              </dd>
            </div>
            <div>
              <dt className="text-muted">Stored bars</dt>
              <dd className="mt-0.5">{fmtInt(current.bars)}</dd>
            </div>
            <div>
              <dt className="text-muted">Range</dt>
              <dd className="mt-0.5 whitespace-nowrap">
                {fmtUtc(current.first_bar_utc).replace(" UTC", "")} to{" "}
                {fmtUtc(current.last_bar_utc)}
              </dd>
            </div>
            <div>
              <dt className="text-muted">Timezone rule</dt>
              <dd className="mt-0.5">
                {current.timezone_rule}{" "}
                {current.timezone_verified ? (
                  <span className="text-sage">verified</span>
                ) : (
                  <span className="text-amber">not yet verified</span>
                )}
              </dd>
            </div>
          </dl>

          <div className="px-2 pb-2 pt-3">
            {bars.kind === "loading" && (
              <p className="flex h-[420px] items-center justify-center text-muted">
                Loading bars…
              </p>
            )}
            {bars.kind === "error" && (
              <p className="flex h-[420px] items-center justify-center text-amber">
                {bars.message}
              </p>
            )}
            {bars.kind === "ok" && (
              <PriceChart
                bars={bars.data}
                label={`${sel.instrument} ${timeframe} candlestick chart from ${current.source}`}
              />
            )}
          </div>
          <p className="border-t border-line px-5 py-2 text-xs text-muted">
            Times in UTC.{" "}
            {bars.kind === "ok" && current.bars > bars.data.length
              ? `Showing the latest ${fmtInt(bars.data.length)} of ${fmtInt(current.bars)} bars.`
              : "Showing all stored bars."}
          </p>
        </>
      ) : (
        <NoData instrument={sel.instrument} />
      )}
    </section>
  );
}

function NoData({ instrument }: { instrument: string }) {
  return (
    <div className="max-w-2xl px-5 py-10">
      <p className="text-lg font-medium">No {instrument} bars stored yet.</p>
      <p className="mt-2 text-muted">
        Export bars from MT5 (View, Symbols, Bars tab, Export Bars) into{" "}
        <code className="text-text">data\raw\</code>, then import from the{" "}
        <code className="text-text">backend</code> folder:
      </p>
      <pre className="mt-3 overflow-x-auto rounded border border-line bg-ink-0 p-3 text-sm">
        {`uv run edge-data import ..\\data\\raw\\FILE.csv --source exness-real --instrument ${instrument} --timeframe M15`}
      </pre>
      <p className="mt-3 text-sm text-muted">
        The full guide is in <code className="text-text">docs/data-import.md</code>.
      </p>
    </div>
  );
}
