"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useApi, type Bench, type DatasetSummary } from "@/lib/api";

const ITEMS = [
  ["/", "Datasets"], ["/episodes", "Episodes"], ["/review", "Review queue"], ["/pipelines", "Pipelines"],
  ["/exports", "Exports"], ["/training", "Training"], ["/evals", "Eval runs"],
] as const;

function TestBench() {
  const { data } = useApi<Bench>("/bench", 5000);
  if (!data) return null;
  const n = data.ports.length;
  return (
    <div className="bench">
      <span className="muted">Test bench</span>
      <b>SO-101 · leader + follower</b>
      <span className={data.connected ? "lime" : "muted"} title={data.ports.join(", ") || "No arm found on USB"}>
        <i className={`dot ${data.connected ? "on" : ""}`} />{data.connected ? "Connected" : n ? `${n} of ${data.arms} arms on USB` : "Not connected"}
      </span>
    </div>
  );
}

export function Sidebar() {
  const path = usePathname();
  const { data } = useApi<DatasetSummary[]>("/datasets", 10000);
  const names = new Set(data?.map((d) => d.name)).size;
  const left = data?.filter((d) => d.kind === "raw").reduce((n, d) => n + d.status.new, 0) ?? 0;
  const count: Record<string, number> = { "/": names, "/review": left };
  const active = (href: string) => (href === "/" ? path === "/" || path.startsWith("/datasets") : path.startsWith(href));
  return (
    <aside className="side">
      <Link href="/" className="brand">
        <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden><path d="M9 3 16.2 12.2 13.4 15H4.6L1.8 12.2Z" fill="none" stroke="var(--lime)" strokeWidth="1.6" strokeLinejoin="round" /></svg>
        <b>Schliff</b>
        <small>by Nebel Labs</small>
      </Link>
      <nav>
        {ITEMS.map(([href, label]) => (
          <Link key={href} href={href} aria-current={active(href) ? "page" : undefined}>{label}{!!count[href] && <span className="num">{count[href]}</span>}</Link>
        ))}
      </nav>
      <TestBench />
    </aside>
  );
}
