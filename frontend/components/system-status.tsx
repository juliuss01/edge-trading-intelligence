"use client";

import type { HealthResponse } from "@/lib/api";
import { useApi } from "@/lib/use-api";

function Row({ label, value, good }: { label: string; value: string; good: boolean }) {
  return (
    <div className="flex items-center justify-between border-b border-line py-3 last:border-0">
      <span className="text-muted">{label}</span>
      <span className={good ? "text-sage" : "text-amber"}>{value}</span>
    </div>
  );
}

export function SystemStatus() {
  // 503 still carries a valid body describing what is down.
  const [state, reload] = useApi<HealthResponse>("/health", [503]);

  return (
    <section className="w-full max-w-md rounded-md border border-line bg-ink-1 p-6">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-lg font-semibold">System status</h2>
        <button
          onClick={reload}
          className="rounded border border-line px-3 py-1 text-sm hover:bg-ink-2"
        >
          Check again
        </button>
      </div>
      {state.kind === "loading" && <p className="text-muted">Checking…</p>}
      {state.kind === "error" && <p className="text-amber">{state.message}</p>}
      {state.kind === "ok" && (
        <div>
          <Row label="API" value={state.data.status} good={state.data.status === "ok"} />
          <Row label="Database" value={state.data.database} good={state.data.database === "ok"} />
          <Row label="Version" value={state.data.version} good />
        </div>
      )}
    </section>
  );
}
