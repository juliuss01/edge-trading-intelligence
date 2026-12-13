"use client";

import { useCallback, useEffect, useState } from "react";

import { apiGet } from "./api";

export type ApiState<T> =
  | { kind: "loading" }
  | { kind: "ok"; data: T }
  | { kind: "error"; message: string };

/** Fetch `path` (relative to /api/v1) and re-fetch when it changes. `null` skips the request. */
export function useApi<T>(path: string | null, okStatuses?: number[]) {
  const [state, setState] = useState<ApiState<T>>({ kind: "loading" });
  const [nonce, setNonce] = useState(0);
  const statusesKey = okStatuses?.join(",") ?? "";

  useEffect(() => {
    if (path === null) return;
    let cancelled = false;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- show loading while re-fetching
    setState({ kind: "loading" });
    apiGet<T>(path, { okStatuses: statusesKey ? statusesKey.split(",").map(Number) : [] })
      .then((data) => !cancelled && setState({ kind: "ok", data }))
      .catch((e: Error) => !cancelled && setState({ kind: "error", message: e.message }));
    return () => {
      cancelled = true;
    };
  }, [path, nonce, statusesKey]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  return [state, reload] as const;
}
