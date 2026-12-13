"use client";

import type { ReactNode } from "react";

import { type ImportRun, type QualityReport, fmtInt, fmtUtc } from "@/lib/api";
import { useApi } from "@/lib/use-api";

import { ImportStatusLabel } from "./import-status";
import { SourceChip } from "./source-chip";

type Verdict = "good" | "review" | "bad" | "none";

const VERDICT: Record<Verdict, { text: string; className: string }> = {
  good: { text: "Looks fine", className: "text-sage" },
  review: { text: "Review", className: "text-amber" },
  bad: { text: "Problem", className: "text-brick" },
  none: { text: "Not checked", className: "text-muted" },
};

function Check({
  title,
  verdict,
  children,
}: {
  title: string;
  verdict: Verdict;
  children: ReactNode;
}) {
  const v = VERDICT[verdict];
  return (
    <section className="border-t border-line pt-4">
      <div className="flex items-baseline justify-between gap-4">
        <h4 className="font-medium">{title}</h4>
        <span className={`text-sm ${v.className}`}>{v.text}</span>
      </div>
      <div className="mt-2 space-y-2 text-sm text-muted">{children}</div>
    </section>
  );
}

export function QualityReportPanel({ runId, onClose }: { runId: number; onClose: () => void }) {
  const [state] = useApi<ImportRun>(`/market-data/imports/${runId}`);

  return (
    <section
      aria-labelledby="report-heading"
      className="rounded-md border border-line bg-ink-1 px-5 py-4"
    >
      <div className="flex items-start justify-between gap-4">
        <h3 id="report-heading" className="text-lg font-semibold">
          Quality report for import #{runId}
        </h3>
        <button
          onClick={onClose}
          className="rounded border border-line px-3 py-1 text-sm hover:bg-ink-2"
        >
          Close report
        </button>
      </div>
      {state.kind === "loading" && <p className="mt-4 text-muted">Loading report…</p>}
      {state.kind === "error" && <p className="mt-4 text-amber">{state.message}</p>}
      {state.kind === "ok" && <ReportBody run={state.data} />}
    </section>
  );
}

function ReportBody({ run }: { run: ImportRun }) {
  const q = run.quality_report;
  return (
    <div className="mt-3">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
        <ImportStatusLabel status={run.status} />
        <span>
          {run.instrument_symbol} {run.timeframe}
          {run.broker_symbol ? <span className="text-muted"> as {run.broker_symbol}</span> : null}
        </span>
        <SourceChip code={run.source_code} kind={run.source_kind} />
        <span className="text-muted">{run.filename}</span>
      </div>

      {run.error && <p className="mt-3 text-brick">{run.error}</p>}

      {q && q.warnings.length > 0 && (
        <ul className="mt-4 space-y-1 rounded border border-amber/40 px-4 py-3 text-sm">
          {q.warnings.map((w) => (
            <li key={w} className="text-amber">
              {w}
            </li>
          ))}
        </ul>
      )}

      {q && (
        <div className="mt-4 grid gap-x-10 gap-y-5 lg:grid-cols-2">
          <RowsCheck run={run} q={q} />
          <TimezoneCheck q={q} />
          <GapsCheck q={q} />
          <JumpsCheck q={q} />
          {q.rows_rejected > 0 && <RejectionsCheck q={q} />}
          {(q.conflicts_with_stored?.length ?? 0) > 0 && <ConflictsCheck q={q} />}
        </div>
      )}
    </div>
  );
}

function RowsCheck({ run, q }: { run: ImportRun; q: QualityReport }) {
  const verdict: Verdict = run.rows_conflicting ? "review" : q.rows_rejected ? "review" : "good";
  const rows: [string, number][] = [
    ["Read from file", run.rows_read],
    ["Stored as new bars", run.rows_inserted],
    ["Already stored (skipped)", run.rows_already_stored],
    ["Differ from stored bars (kept old)", run.rows_conflicting],
    ["Rejected", run.rows_rejected],
    ["Identical duplicates dropped", q.identical_duplicates_dropped],
  ];
  return (
    <Check title="Rows" verdict={verdict}>
      <dl className="grid grid-cols-[1fr_auto] gap-x-6 gap-y-1">
        {rows.map(([label, n]) => (
          <div key={label} className="contents">
            <dt>{label}</dt>
            <dd className="text-right text-text">{fmtInt(n)}</dd>
          </div>
        ))}
      </dl>
      <p>
        Bars from {fmtUtc(q.first_bar_utc)} to {fmtUtc(q.last_bar_utc)}, converted using the{" "}
        <span className="text-text">{q.timezone_rule}</span> timezone rule.
      </p>
    </Check>
  );
}

function TimezoneCheck({ q }: { q: QualityReport }) {
  const t = q.timezone_check;
  const verdict: Verdict = t.status === "pass" ? "good" : t.status === "fail" ? "bad" : "none";
  return (
    <Check title="Timezone" verdict={verdict}>
      {t.status === "pass" || t.status === "fail" ? (
        <>
          <p>
            US indices are most active right after the 09:30 New York open. In this file the most
            active time is <span className="text-text">{t.peak_volatility_new_york}</span> New York
            time.
          </p>
          {t.hint && <p className="text-brick">{t.hint}</p>}
          <p>Based on {t.trading_days} trading days.</p>
        </>
      ) : (
        <p>Not checked: {t.reason}.</p>
      )}
    </Check>
  );
}

function GapsCheck({ q }: { q: QualityReport }) {
  const g = q.gaps;
  return (
    <Check title="Gaps" verdict={g.irregular_gap_count ? "review" : "good"}>
      <p>
        {g.weekend_gaps === 0
          ? "No weekend closures in this range."
          : `${fmtInt(g.weekend_gaps)} weekend closure${g.weekend_gaps === 1 ? "" : "s"}, which is normal.`}
      </p>
      {g.recurring_patterns.length > 0 && (
        <div>
          <p>Repeating gaps, usually the daily trading break:</p>
          <ul className="mt-1 space-y-0.5 text-text">
            {g.recurring_patterns.map((p) => (
              <li key={`${p.starts_utc}-${p.missing_bars}`}>
                From {p.starts_utc} UTC, {p.missing_bars} bars, seen {fmtInt(p.occurrences)} times
              </li>
            ))}
          </ul>
        </div>
      )}
      {g.irregular_gap_count === 0 ? (
        <p>No unexplained gaps.</p>
      ) : (
        <div>
          <p>
            {fmtInt(g.irregular_gap_count)} unexplained gap{g.irregular_gap_count === 1 ? "" : "s"}{" "}
            ({fmtInt(g.irregular_missing_bars)} missing bars). These are holidays or missing data;
            check the largest:
          </p>
          <ul className="mt-1 space-y-0.5 text-text">
            {g.largest_irregular_gaps.slice(0, 5).map((x) => (
              <li key={x.first_missing_utc}>
                {fmtUtc(x.first_missing_utc)}, {fmtInt(x.missing_bars)} bars missing
              </li>
            ))}
          </ul>
        </div>
      )}
    </Check>
  );
}

function JumpsCheck({ q }: { q: QualityReport }) {
  const j = q.price_jumps;
  const pct = `${(j.threshold * 100).toFixed(0)}%`;
  return (
    <Check title="Price jumps" verdict={j.count ? "review" : "good"}>
      {j.count === 0 ? (
        <p>No bar opened more than {pct} away from the previous close.</p>
      ) : (
        <>
          <p>
            {fmtInt(j.count)} bar{j.count === 1 ? "" : "s"} opened more than {pct} away from the
            previous close: bad data, or a futures rollover.
          </p>
          <ul className="space-y-0.5 text-text">
            {j.largest.slice(0, 5).map((x) => (
              <li key={x.bar_open_utc}>
                {fmtUtc(x.bar_open_utc)}: {x.previous_close} to {x.open} ({x.change_pct}%)
              </li>
            ))}
          </ul>
        </>
      )}
    </Check>
  );
}

function RejectionsCheck({ q }: { q: QualityReport }) {
  return (
    <Check title="Rejected rows" verdict="review">
      <ul className="space-y-0.5">
        {Object.entries(q.rejection_counts).map(([reason, n]) => (
          <li key={reason}>
            <span className="text-text">{fmtInt(n)}</span> {reason}
          </li>
        ))}
      </ul>
      <p>First examples, by line number in the file:</p>
      <ul className="space-y-0.5 text-text">
        {q.rejected_examples.slice(0, 8).map((x) => (
          <li key={x.line}>
            Line {x.line}: {x.reason}
          </li>
        ))}
      </ul>
    </Check>
  );
}

function ConflictsCheck({ q }: { q: QualityReport }) {
  return (
    <Check title="Differences from stored bars" verdict="review">
      <p>The stored values were kept. Nothing is overwritten automatically.</p>
      <ul className="space-y-0.5 text-text">
        {q.conflicts_with_stored!.slice(0, 5).map((c) => (
          <li key={c.bar_open_utc}>
            {fmtUtc(c.bar_open_utc)}: stored close {c.stored.close}, file close {c.file.close}
          </li>
        ))}
      </ul>
    </Check>
  );
}
