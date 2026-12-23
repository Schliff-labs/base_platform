"use client";

import Link from "next/link";
import { ErrorNote } from "@/components/ui";
import { pct, plural, useApi, type Metrics, type Share } from "@/lib/api";

const range = (s: Share) => `${s.part} of ${s.whole} · 95% interval ${pct(s.low)}–${pct(s.high)}`;
const hours = (h: number) => (h > 0 && h < 1 ? `${Math.round(h * 60)} min` : `${h.toFixed(1)} h`);

function Weeks({ weeks }: { weeks: Metrics["weeks"] }) {
  const max = Math.max(...weeks.map((w) => w.hours));
  return (
    <div className="weeks" role="img" aria-label={weeks.map((w) => `Week of ${w.week}: ${hours(w.hours)}`).join(". ")}>
      {weeks.map((w) => (
        <div key={w.week}>
          <span className="num">{w.hours ? hours(w.hours) : ""}</span>
          <div className="slot"><div className="bar" style={{ height: max ? `${(w.hours / max) * 100}%` : 0 }} /></div>
          <span className="num">{new Date(w.week).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" })}</span>
        </div>
      ))}
    </div>
  );
}

export default function MetricsPage() {
  const { data: m, error } = useApi<Metrics>("/metrics");
  if (!m) return <ErrorNote>{error}</ErrorNote>;
  const latest = m.receipts.at(-1);
  return (
    <>
      <div className="head"><div><h1>Metrics</h1>
        <p>{plural(m.datasets, "raw dataset")} counted{m.left_out > 0 && `, ${m.left_out} left out`}. Choose what counts under Recording details on each dataset.</p></div></div>
      <div className="stats six">
        <div className="card">Cost per usable hour
          <p className="figure num">{m.cost_per_hour === null ? "—" : `€${Math.round(m.cost_per_hour).toLocaleString("en")}`}</p>
          {m.costed ? `€${m.cost_eur?.toLocaleString("en")} across ${plural(m.costed, "dataset")}${m.costed < m.datasets ? `, ${m.datasets - m.costed} without a cost` : ""}` : "Enter a cost on a dataset"}
        </div>
        <div className="card">QA pass rate<p className="figure num">{m.qa_pass ? pct(m.qa_pass.share) : "—"}</p>{m.qa_pass ? range(m.qa_pass) : "Run the pipeline first"}</div>
        <div className="card">Processed without a person<p className="figure num">{m.no_person ? pct(m.no_person.share) : "—"}</p>{m.no_person ? `${m.no_person.part} of ${m.no_person.whole} decided episodes` : "Counts decisions from now on"}</div>
        <div className="card">Usable hours, total<p className="figure num">{hours(m.usable_hours)}</p>Kept, with consent</div>
        <Link href="/labels" className="card">Automatic labels correct<p className="figure num">{m.label_accuracy ? pct(m.label_accuracy.share) : "—"}</p>{m.label_accuracy ? range(m.label_accuracy) : "Check 50 to find out"}</Link>
        <Link href="/evals" className={`card ${latest ? "on" : ""}`}>Robot success, raw to refined
          <p className="figure num">{latest ? `${pct(latest.raw.rate)} → ${pct(latest.curated.rate)}` : "—"}</p>
          {latest ? `${latest.name} · p = ${latest.p.toFixed(2)}` : "Needs robot trials on both"}
        </Link>
      </div>
      <section className="card"><h2>Usable hours per week, by import date</h2><Weeks weeks={m.weeks} /></section>
    </>
  );
}
