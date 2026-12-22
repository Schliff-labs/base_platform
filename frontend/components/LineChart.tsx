"use client";

import { useEffect, useRef, useState } from "react";

export interface Series { name: string; values: number[]; color?: string }

const PAD = { top: 10, right: 12, bottom: 22, left: 44 };

function ticks(min: number, max: number, count: number): number[] {
  const raw = (max - min) / count || 1;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const out = [];
  for (let v = Math.ceil(min / step) * step; v <= max + step * 1e-6; v += step) out.push(Number(v.toPrecision(10)));
  return out;
}

const ink = (s: Series, i: number) => s.color ?? `var(--series-${i + 1})`;
const short = (v: number) => (Math.abs(v) >= 1000 ? `${+(v / 1000).toFixed(1)}k` : `${+v.toFixed(2)}`);

/** Lines over a shared x axis. `cursor` draws a playhead; clicking calls `onSeek`. */
export function LineChart({ x, series, height = 160, log = false, xUnit = "", cursor, onSeek, label }: {
  x: number[]; series: Series[]; height?: number; log?: boolean; xUnit?: string; cursor?: number;
  onSeek?: (x: number) => void; label: string;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  const [hover, setHover] = useState<number | null>(null);
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    if (box.current) observer.observe(box.current);
    return () => observer.disconnect();
  }, []);

  if (x.length < 2) return <p className="muted">Not enough points to draw yet.</p>;
  const f = (v: number) => (log ? Math.log10(Math.max(v, 1e-9)) : v);
  const all = series.flatMap((s) => s.values);
  let [lo, hi] = [Math.min(...all), Math.max(...all)];
  if (log) [lo, hi] = [f(lo), f(hi)];
  const margin = (hi - lo || 1) * 0.06;
  lo -= margin;
  hi += margin;
  const [x0, x1] = [x[0], x[x.length - 1]];
  const innerW = Math.max(10, width - PAD.left - PAD.right);
  const innerH = height - PAD.top - PAD.bottom;
  const px = (v: number) => PAD.left + ((v - x0) / (x1 - x0)) * innerW;
  const py = (v: number) => PAD.top + (1 - (f(v) - lo) / (hi - lo)) * innerH;
  const yTicks = log
    ? [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200].filter((v) => f(v) >= lo && f(v) <= hi)
    : ticks(lo, hi, 4);

  const at = (clientX: number) => {
    const rect = box.current!.getBoundingClientRect();
    return x0 + ((clientX - rect.left - PAD.left) / innerW) * (x1 - x0);
  };
  const nearest = (v: number) => x.reduce((best, xi, i) => (Math.abs(xi - v) < Math.abs(x[best] - v) ? i : best), 0);

  return (
    <div className="chart" ref={box}>
      {series.length > 1 && (
        <ul className="legend">
          {series.map((s, i) => <li key={s.name}><span style={{ background: ink(s, i) }} />{s.name}</li>)}
        </ul>
      )}
      <svg
        width={width} height={height} role="img" aria-label={label} style={{ cursor: onSeek ? "pointer" : undefined }}
        onPointerMove={(e) => setHover(nearest(at(e.clientX)))}
        onPointerLeave={() => setHover(null)}
        onClick={(e) => onSeek?.(Math.min(x1, Math.max(x0, at(e.clientX))))}
      >
        <rect width={width} height={height} fill="transparent" />
        {yTicks.map((v) => (
          <g key={v}>
            <line x1={PAD.left} x2={width - PAD.right} y1={py(v)} y2={py(v)} className="grid" />
            <text x={PAD.left - 8} y={py(v) + 4} textAnchor="end">{short(v)}</text>
          </g>
        ))}
        {ticks(x0, x1, 6).map((v) => <text key={v} x={px(v)} y={height - 5} textAnchor="middle">{short(v)}{xUnit}</text>)}
        {series.map((s, i) => (
          <polyline key={s.name} points={s.values.map((v, k) => `${px(x[k]).toFixed(1)},${py(v).toFixed(1)}`).join(" ")}
            fill="none" stroke={ink(s, i)} strokeWidth={2} strokeLinejoin="round" />
        ))}
        {cursor !== undefined && <line x1={px(cursor)} x2={px(cursor)} y1={PAD.top} y2={height - PAD.bottom} className="playhead" />}
        {hover !== null && hover < x.length && (
          <g pointerEvents="none">
            <line x1={px(x[hover])} x2={px(x[hover])} y1={PAD.top} y2={height - PAD.bottom} className="crosshair" />
            {series.map((s, i) => (
              <circle key={s.name} cx={px(x[hover])} cy={py(s.values[hover])} r={4} fill={ink(s, i)} stroke="var(--surface)" strokeWidth={2} />
            ))}
          </g>
        )}
      </svg>
      {hover !== null && hover < x.length && (
        <div className="tooltip" style={px(x[hover]) > width / 2 ? { right: width - px(x[hover]) + 10 } : { left: px(x[hover]) + 10 }}>
          <b>{short(x[hover])}{xUnit}</b>
          {series.map((s, i) => (
            <div key={s.name}><span style={{ background: ink(s, i) }} />{s.name}<em>{s.values[hover].toFixed(2)}</em></div>
          ))}
        </div>
      )}
    </div>
  );
}
