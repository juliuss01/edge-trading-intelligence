"use client";

import { useCallback, useEffect, useState } from "react";

import { API_URL, fetchHealth, type HealthResponse } from "@/lib/api";

type State =
  | { kind: "loading" }
  | { kind: "ok"; data: HealthResponse }
  | { kind: "error"; message: string };

function Row({ label, value, good }: { label: string; value: string; good: boolean }) {
  return (
    <div className="flex items-center justify-between border-b border-zinc-800 py-3 last:border-0">
      <span className="text-zinc-400">{label}</span>
      <span className={`font-mono ${good ? "text-emerald-400" : "text-amber-400"}`}>{value}</span>
    </div>
  );
}

export function SystemStatus() {
  const [state, setState] = useState<State>({ kind: "loading" });

  const load = useCallback(async () => {
    setState({ kind: "loading" });
    try {
      setState({ kind: "ok", data: await fetchHealth() });
    } catch {
      setState({ kind: "error", message: `Cannot reach the backend at ${API_URL}. Is it running?` });
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- initial data load
    void load();
  }, [load]);

  return (
    <section className="w-full max-w-md rounded-lg border border-zinc-800 bg-zinc-900 p-6">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-lg font-semibold">System status</h2>
        <button
          onClick={load}
          className="rounded border border-zinc-700 px-3 py-1 text-sm hover:bg-zinc-800"
        >
          Refresh
        </button>
      </div>
      {state.kind === "loading" && <p className="text-zinc-400">Checking…</p>}
      {state.kind === "error" && <p className="text-amber-400">{state.message}</p>}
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
