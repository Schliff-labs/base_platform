import type { Point } from "@/lib/api";

export interface PushPath { name: string; points: (Point | null)[]; color: string; dot?: string }

/** The table from above, to scale: four cards, the note, and where the object went. */
export function PushMap({ cards, note, paths, label, className = "" }: { cards: Point[][]; note: Point; paths: PushPath[]; label: string; className?: string }) {
  const corners = cards.flat();
  const [xs, ys] = [corners.map((p) => p[0]), corners.map((p) => p[1])];
  const [x, y] = [Math.min(...xs) - 1, Math.min(...ys) - 1];
  const list = (points: (Point | null)[]) => points.filter((p) => p !== null).map((p) => p.join(",")).join(" ");
  return (
    <svg className={`pushmap ${className}`} role="img" aria-label={label} viewBox={`${x} ${y} ${Math.max(...xs) - x + 1} ${Math.max(...ys) - y + 1}`}>
      {cards.map((c, i) => <polygon key={i} points={list(c)} fill="var(--raised)" stroke="var(--line-strong)" strokeWidth={0.12} />)}
      <rect x={note[0] - 1.8} y={note[1] - 1.8} width={3.6} height={3.6} fill="var(--text)" opacity={0.9} />
      {paths.map((p) => (
        <g key={p.name}>
          <title>{p.name}</title>
          <polyline points={list(p.points)} fill="none" stroke={p.color} strokeWidth={p.dot ? 0.45 : 0.22} strokeLinejoin="round" strokeLinecap="round" opacity={p.dot ? 1 : 0.7} />
          {(() => {
            const start = p.points.find((q) => q !== null);
            if (!start) return null;
            return p.dot
              ? <><circle cx={start[0]} cy={start[1]} r={1.15} fill={p.color} /><text x={start[0]} y={start[1] + 0.5} fontSize={1.5} fontWeight={600} textAnchor="middle" fill="var(--ink)">{p.dot}</text></>
              : <circle cx={start[0]} cy={start[1]} r={0.4} fill={p.color} />;
          })()}
        </g>
      ))}
    </svg>
  );
}
