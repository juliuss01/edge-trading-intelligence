import type { SourceKind } from "@/lib/api";

/** A data source's name. Synthetic sources are hatched and say so in words, not only colour. */
export function SourceChip({ code, kind }: { code: string; kind: SourceKind }) {
  if (kind === "synthetic") {
    return (
      <span
        className="hatch-synthetic inline-flex items-center whitespace-nowrap gap-1.5 rounded border border-amber/60 px-2 py-0.5 text-sm"
        title="Synthetic: computer-generated, not market prices"
      >
        {code}
        <span className="text-xs text-amber">synthetic</span>
      </span>
    );
  }
  return (
    <span className="inline-flex items-center whitespace-nowrap rounded border border-line px-2 py-0.5 text-sm">
      {code}
    </span>
  );
}
