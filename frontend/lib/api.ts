// Base URL of the FastAPI backend. Set NEXT_PUBLIC_API_URL in frontend/.env.local to override.
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {}

export async function apiGet<T>(path: string, init?: { okStatuses?: number[] }): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/v1${path}`, { cache: "no-store" });
  } catch {
    throw new ApiError(
      `Can't reach the EDGE API at ${API_URL}. Start the backend (uv run uvicorn edge.main:app --reload) and try again.`,
    );
  }
  if (!res.ok && !(init?.okStatuses ?? []).includes(res.status)) {
    const body = await res.json().catch(() => null);
    throw new ApiError(body?.detail ?? `The API answered HTTP ${res.status}.`);
  }
  return (await res.json()) as T;
}

// ---------- types mirroring backend/src/edge/api ----------

export type HealthResponse = {
  status: "ok" | "degraded";
  database: "ok" | "unavailable";
  version: string;
};

export type Instrument = {
  symbol: string;
  name: string;
  asset_class: "index" | "fx" | "metal";
  is_primary: boolean;
  exchange_timezone: string | null;
};

export type SourceKind = "mt5" | "csv" | "api" | "synthetic";

export type DataSource = {
  code: string;
  kind: SourceKind;
  broker: string | null;
  timezone_rule: string;
  timezone_verified: boolean;
  description: string | null;
};

export type Coverage = {
  source: string;
  source_kind: SourceKind;
  timezone_rule: string;
  timezone_verified: boolean;
  instrument: string;
  timeframe: string;
  bars: number;
  first_bar_utc: string;
  last_bar_utc: string;
};

export type Bar = {
  bar_open_utc: string;
  open: string;
  high: string;
  low: string;
  close: string;
  tick_volume: number | null;
  real_volume: number | null;
  spread: number | null;
};

export type ImportStatus = "running" | "completed" | "completed_with_warnings" | "failed";

export type QualityReport = {
  rows_read: number;
  rows_valid: number;
  rows_rejected: number;
  identical_duplicates_dropped: number;
  rejection_counts: Record<string, number>;
  rejected_examples: { line: number; reason: string }[];
  timezone_rule: string;
  first_bar_utc: string | null;
  last_bar_utc: string | null;
  gaps: {
    weekend_gaps: number;
    recurring_patterns: { starts_utc: string; missing_bars: number; occurrences: number }[];
    irregular_gap_count: number;
    irregular_missing_bars: number;
    largest_irregular_gaps: {
      first_missing_utc: string;
      next_bar_utc: string;
      missing_bars: number;
    }[];
  };
  price_jumps: {
    threshold: number;
    count: number;
    largest: { bar_open_utc: string; previous_close: number; open: number; change_pct: number }[];
  };
  timezone_check: {
    status: "pass" | "fail" | "insufficient_data" | "not_applicable";
    reason?: string;
    peak_volatility_new_york?: string;
    expected_new_york?: string;
    top_times_new_york?: string[];
    trading_days?: number;
    hint?: string;
  };
  conflicts_with_stored?: {
    bar_open_utc: string;
    stored: Record<string, string>;
    file: Record<string, string>;
  }[];
  warnings: string[];
};

export type ImportRun = {
  id: number;
  status: ImportStatus;
  source_code: string;
  source_kind: SourceKind;
  instrument_symbol: string;
  timeframe: string;
  filename: string | null;
  file_format: string | null;
  broker_symbol: string | null;
  rows_read: number;
  rows_inserted: number;
  rows_already_stored: number;
  rows_conflicting: number;
  rows_rejected: number;
  error: string | null;
  started_at: string;
  finished_at: string | null;
  quality_report: QualityReport | null;
};

// ---------- formatting ----------

const nf = new Intl.NumberFormat("en-US");
export const fmtInt = (n: number) => nf.format(n);

/** Always UTC and unambiguous, e.g. "2026-02-02 14:30 UTC". */
export function fmtUtc(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return `${d.toISOString().slice(0, 16).replace("T", " ")} UTC`;
}
