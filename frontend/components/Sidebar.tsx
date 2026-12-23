"use client";

import { Mark } from "@/components/Mark";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { api, useApi, type AuthState, type Bench, type DatasetSummary, type SampleRequest } from "@/lib/api";

const ITEMS = [
  ["/datasets", "Datasets"], ["/episodes", "Episodes"], ["/review", "Review queue"], ["/labels", "Label check"], ["/pipelines", "Pipelines"],
  ["/exports", "Exports"], ["/training", "Training"], ["/evals", "Eval runs"], ["/metrics", "Metrics"], ["/contributors", "Contributors"], ["/requests", "Requests"],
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

function Account() {
  const { data } = useApi<AuthState>("/auth");
  if (!data?.email) return null;
  return (
    <div className="account">
      <span title={data.email}>{data.email}</span>
      <button className="plain" onClick={() => api("/auth", "DELETE").then(() => location.assign("/"))}>Sign out</button>
    </div>
  );
}

export function Sidebar() {
  const path = usePathname();
  const { data } = useApi<DatasetSummary[]>("/datasets", 10000);
  const { data: requests } = useApi<SampleRequest[]>("/requests", 30000);
  const names = new Set(data?.map((d) => d.name)).size;
  const left = data?.filter((d) => d.kind === "raw").reduce((n, d) => n + d.status.new, 0) ?? 0;
  const count: Record<string, number> = { "/datasets": names, "/review": left, "/requests": requests?.length ?? 0 };
  return (
    <aside className="side">
      <Link href="/" className="brand">
        <Mark />
        <b>Schliff Labs</b>
      </Link>
      <nav>
        {ITEMS.map(([href, label]) => (
          <Link key={href} href={href} aria-current={path.startsWith(href) ? "page" : undefined}>{label}{!!count[href] && <span className="num">{count[href]}</span>}</Link>
        ))}
      </nav>
      <TestBench />
      <Account />
    </aside>
  );
}
