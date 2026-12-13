"use client";

import { type ImportRun, fmtInt, fmtUtc } from "@/lib/api";

import { ImportStatusLabel } from "./import-status";
import { SourceChip } from "./source-chip";

export function ImportsTable({
  runs,
  selectedId,
  onSelect,
}: {
  runs: ImportRun[];
  selectedId: number | null;
  onSelect: (id: number) => void;
}) {
  if (runs.length === 0) {
    return (
      <p className="px-5 py-8 text-muted">
        No imports yet. Each file you import appears here with its quality report.
      </p>
    );
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[720px] text-left text-sm">
        <caption className="sr-only">Import history, newest first</caption>
        <thead className="text-muted">
          <tr className="border-b border-line">
            <th scope="col" className="px-5 py-2 font-normal">Import</th>
            <th scope="col" className="px-3 py-2 font-normal">Result</th>
            <th scope="col" className="px-3 py-2 font-normal">Data</th>
            <th scope="col" className="px-3 py-2 font-normal">Source</th>
            <th scope="col" className="px-3 py-2 text-right font-normal">New bars</th>
            <th scope="col" className="px-3 py-2 text-right font-normal">Rejected</th>
            <th scope="col" className="px-5 py-2 font-normal">Imported</th>
          </tr>
        </thead>
        <tbody>
          {runs.map((r) => {
            const selected = r.id === selectedId;
            return (
              <tr
                key={r.id}
                className={`border-b border-line last:border-0 ${
                  selected ? "bg-ink-2" : "hover:bg-ink-2/60"
                }`}
              >
                <td className="px-5 py-2.5">
                  <button
                    onClick={() => onSelect(r.id)}
                    aria-pressed={selected}
                    className="text-left text-steel underline-offset-2 hover:underline"
                    title={r.filename ?? undefined}
                  >
                    #{r.id}
                    <span className="block max-w-[14rem] truncate text-xs text-muted">
                      {r.filename ?? "no file name"}
                    </span>
                  </button>
                </td>
                <td className="px-3 py-2.5">
                  <ImportStatusLabel status={r.status} />
                </td>
                <td className="px-3 py-2.5 whitespace-nowrap">
                  {r.instrument_symbol} {r.timeframe}
                </td>
                <td className="px-3 py-2.5">
                  <SourceChip code={r.source_code} kind={r.source_kind} />
                </td>
                <td className="px-3 py-2.5 text-right">
                  {fmtInt(r.rows_inserted)}
                  <span className="text-muted"> / {fmtInt(r.rows_read)}</span>
                </td>
                <td className={`px-3 py-2.5 text-right ${r.rows_rejected ? "text-amber" : ""}`}>
                  {fmtInt(r.rows_rejected)}
                </td>
                <td className="px-5 py-2.5 whitespace-nowrap text-muted">
                  {fmtUtc(r.started_at)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
