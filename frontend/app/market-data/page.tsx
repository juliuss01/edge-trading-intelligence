import type { Metadata } from "next";

import { MarketDataView } from "@/components/market-data/market-data-view";

export const metadata: Metadata = { title: "EDGE: Market data" };

export default function MarketDataPage() {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-8">
      <div className="mb-6">
        <h1 className="text-2xl font-semibold">Market data</h1>
        <p className="mt-1 max-w-[70ch] text-muted">
          The price bars stored in EDGE, where each came from, and how clean each import was.
        </p>
      </div>
      <MarketDataView />
    </main>
  );
}
