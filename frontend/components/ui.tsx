"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { human, type Label, type Segment, type Status } from "@/lib/api";

export function Nav() {
  const path = usePathname();
  const items = [
    ["/", "Datasets", path === "/" || path.startsWith("/datasets") || path.startsWith("/episodes")],
    ["/training", "Training", path.startsWith("/training")],
    ["/evals", "Robot results", path.startsWith("/evals")],
  ] as const;
  return (
    <header className="nav">
      <Link href="/" className="brand">Schliff Labs</Link>
      <nav>
        {items.map(([href, label, active]) => (
          <Link key={href} href={href} aria-current={active ? "page" : undefined}>{label}</Link>
        ))}
      </nav>
    </header>
  );
}

const STATUS_ICON: Record<string, string> = { kept: "✓", rejected: "✕", new: "○", done: "✓", failed: "✕", running: "●", stopped: "■", interrupted: "■" };
const STATUS_TONE: Record<string, string> = { kept: "good", done: "good", rejected: "bad", failed: "bad", running: "info" };

export function StatusBadge({ status }: { status: Status | string }) {
  const text = status === "new" ? "not reviewed" : status;
  return <span className={`badge ${STATUS_TONE[status] ?? ""}`}><i aria-hidden>{STATUS_ICON[status]}</i>{text}</span>;
}

export const Flag = ({ name, count }: { name: string; count?: number }) => (
  <span className="badge warn"><i aria-hidden>!</i>{human(name)}{count !== undefined && ` · ${count}`}</span>
);

export const ErrorNote = ({ children }: { children: ReactNode }) => (children ? <p className="error" role="alert">{children}</p> : null);

export function Progress({ value, label }: { value: number; label: string }) {
  return (
    <div className="progress">
      <div role="progressbar" aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
        <span style={{ width: `${Math.min(100, value * 100)}%` }} />
      </div>
      <small>{label}</small>
    </div>
  );
}

export const segmentColor = (label: Label) => `var(--seg-${label})`;

/** Thin strip of an episode's sub-steps, for lists. */
export function SegmentStrip({ segments, duration }: { segments: Segment[]; duration: number }) {
  if (!segments.length) return <span className="muted">–</span>;
  return (
    <span className="strip" role="img" aria-label={segments.map((s) => s.label).join(", ")}>
      {segments.map((s, i) => (
        <span
          key={i}
          title={`${s.label} ${s.t_start.toFixed(1)}–${s.t_end.toFixed(1)} s`}
          style={{ left: `${(s.t_start / duration) * 100}%`, width: `${((s.t_end - s.t_start) / duration) * 100}%`, background: segmentColor(s.label) }}
        />
      ))}
    </span>
  );
}
