"use client";

import { ErrorNote } from "@/components/ui";
import { human, useApi, type Job, type ModuleInfo } from "@/lib/api";

const EXAMPLE = `from datalab.core.registry import Check, ModuleResult, register

@register
class MyCheck:
    name = "my_check"
    title = "My check"
    stage = "qa"             # or "segment"
    sources = ("teleop",)    # and/or "egocentric"
    description = "What it looks for"

    def run(self, episode, ctx) -> ModuleResult:
        signals = ctx.signals(episode)    # state, action, time
        ok = len(signals.t) > 30
        return ModuleResult(
            score=1.0 if ok else 0.0,
            flags=[] if ok else ["my_flag"],
            checks=[Check("Long enough", None, ok)],
        )`;

const tone = (s: Job["status"]) => (s === "done" ? "lime" : s === "failed" ? "fail" : "");

export default function PipelinesPage() {
  const modules = useApi<ModuleInfo[]>("/modules");
  const jobs = useApi<Job[]>("/jobs", 3000);
  return (
    <>
      <div className="head"><div><h1>Pipelines</h1><p>The steps every recording goes through before review.</p></div></div>
      <ErrorNote>{modules.error || jobs.error}</ErrorNote>
      <div className="stack">
        <section className="card table">
          <header><h2>Modules</h2></header>
          <div className="scroll"><table>
            <thead><tr><th>Module</th><th>What it checks</th><th>Works on</th><th>Step</th></tr></thead>
            <tbody>{modules.data?.map((m) => (
              <tr key={m.name}><td>{m.title}<br /><small className="mono">{m.name}</small></td><td>{m.description}</td><td>{m.sources.join(", ")}</td><td>{m.stage === "qa" ? "Quality" : "Labels"}</td></tr>
            ))}</tbody>
          </table></div>
        </section>
        <section className="card" id="add">
          <h2>Add a module</h2>
          <p className="muted" style={{ marginBottom: 10 }}>Save a file like this in <code>backend/datalab/modules/</code> and restart the backend. It then appears in every pipeline.</p>
          <pre style={{ maxHeight: "none" }}>{EXAMPLE}</pre>
        </section>
        <section className="card table">
          <header><h2>Recent runs</h2></header>
          {jobs.data?.length ? (
            <div className="scroll"><table>
              <thead><tr><th>Run</th><th>Step</th><th>Status</th><th>Detail</th></tr></thead>
              <tbody>{jobs.data.map((j) => (
                <tr key={j.id}><td className="mono">{j.id}</td><td>{human(j.kind)}</td><td className={tone(j.status)}>{human(j.status)}</td>
                  <td style={{ overflowWrap: "anywhere" }}>{j.error || Object.entries(j.result).filter(([k]) => k !== "dataset_id").map(([k, v]) => `${human(k)}: ${Array.isArray(v) ? v.join(", ") : v}`).join(" · ") || human(j.message)}</td></tr>
              ))}</tbody>
            </table></div>
          ) : <p className="empty">Nothing has run yet.</p>}
        </section>
      </div>
    </>
  );
}
