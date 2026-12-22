import type { ReactNode } from "react";
import { human, type EpisodeRow, type Segment, type Status } from "@/lib/api";

export const ErrorNote = ({ children }: { children: ReactNode }) => (children ? <p className="error" role="alert">{children}</p> : null);

export const Meter = ({ value, tone = "", label }: { value: number; tone?: string; label: string }) => (
  <div className={`meter ${tone}`} role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(value * 100)}>
    <span style={{ width: `${Math.min(100, Math.max(0, value * 100))}%` }} />
  </div>
);

export const Flag = ({ name, text }: { name: string; text?: string }) => <span className="flag">{text ?? human(name)}</span>;

const STATUS: Record<Status, [string, string]> = { kept: ["Kept", "lime"], rejected: ["Rejected", "muted"], new: ["Review", ""] };
export const StatusText = ({ status }: { status: Status }) => <span className={STATUS[status][1]}>{STATUS[status][0]}</span>;

export function Score({ e }: { e: EpisodeRow }) {
  if (e.score === null) return <span className="muted">—</span>;
  const tone = e.status === "kept" ? "lime" : e.status === "rejected" ? "grey" : "";
  return <div className="score num"><Meter value={e.score} tone={tone} label="QA score" />{e.score.toFixed(2)}</div>;
}

const LIGHT = new Set(["grasp", "place"]);

/** An episode's sub-steps to scale, with an optional playhead. */
export function SegmentBar({ segments, duration, time, onSeek }: { segments: Segment[]; duration: number; time?: number; onSeek?: (t: number) => void }) {
  return (
    <div className="segbar" onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); onSeek?.(((e.clientX - r.left) / r.width) * duration); }}>
      {segments.map((s, i) => {
        const share = (s.t_end - s.t_start) / duration;
        return (
          <span key={i} title={`${s.label} ${s.t_start.toFixed(1)}–${s.t_end.toFixed(1)} s`}
            style={{ left: `${(s.t_start / duration) * 100}%`, width: `${share * 100}%`, background: `var(--seg-${s.label})`, color: LIGHT.has(s.label) ? "var(--ink)" : undefined, padding: share < 0.12 ? 0 : undefined }}>
            {share >= 0.12 && s.label}
          </span>
        );
      })}
      {time !== undefined && <i style={{ left: `${Math.min(100, (time / duration) * 100)}%` }} />}
    </div>
  );
}
