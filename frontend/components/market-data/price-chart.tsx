"use client";

import {
  CandlestickSeries,
  ColorType,
  createChart,
  type CandlestickData,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef } from "react";

import type { Bar } from "@/lib/api";

// Read the palette from the CSS tokens so the chart and the page always agree.
function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

export function PriceChart({ bars, label }: { bars: Bar[]; label: string }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const [muted, line, ink2, sage, brick] = [
      "--color-muted",
      "--color-line",
      "--color-ink-2",
      "--color-sage",
      "--color-brick",
    ].map(token);

    const chart = createChart(el, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: muted,
        fontFamily: '"IBM Plex Sans", sans-serif',
        // Required by the lightweight-charts licence (Apache-2.0 NOTICE).
        attributionLogo: true,
      },
      grid: { vertLines: { color: ink2 }, horzLines: { color: ink2 } },
      rightPriceScale: { borderColor: line },
      timeScale: { borderColor: line, timeVisible: true, secondsVisible: false },
      localization: { locale: "en-US" },
    });
    const series = chart.addSeries(CandlestickSeries, {
      upColor: sage,
      downColor: brick,
      wickUpColor: sage,
      wickDownColor: brick,
      borderVisible: false,
    });
    const data: CandlestickData<UTCTimestamp>[] = bars.map((b) => ({
      time: (Date.parse(b.bar_open_utc) / 1000) as UTCTimestamp,
      open: Number(b.open),
      high: Number(b.high),
      low: Number(b.low),
      close: Number(b.close),
    }));
    series.setData(data);
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [bars]);

  return <div ref={ref} role="img" aria-label={label} className="h-[420px] w-full" />;
}
