"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { ErrorNote } from "@/components/ui";
import { api, pct, useApi, type Comparison, type DatasetSummary, type EvalRun, type Receipt, type Result, type TrainRun } from "@/lib/api";

const signed = (x: number) => {
  const n = Math.round(x * 100);
  return `${n > 0 ? "+" : n < 0 ? "−" : ""}${Math.abs(n)}`;
};

function ResultBar({ name, r }: { name: string; r: Result }) {
  return (
    <div className={`result ${name.endsWith("curated") ? "curated" : ""}`} title={`${r.successes} of ${r.trials} succeeded. 95% interval ${pct(r.low)} to ${pct(r.high)}`}>
      <span>{name}</span>
      <div className="track">
        <div className="fill" style={{ width: pct(r.rate) }} />
        <div className="range" style={{ left: `${r.low * 100}%`, width: `${(r.high - r.low) * 100}%` }} />
      </div>
      <span className="num">{r.successes}/{r.trials} <small>({pct(r.low)}–{pct(r.high)})</small></span>
    </div>
  );
}

function Compare({ c }: { c: Comparison }) {
  const clear = c.low > 0 || c.high < 0;
  return (
    <div style={{ marginTop: 14 }}>
      <p className="figure num">{signed(c.diff)} points</p>
      <p className="muted">v{c.raw_version} raw to v{c.curated_version} curated, {c.raw.policy.toUpperCase()}, {c.raw.train_steps.toLocaleString("en")} steps</p>
      <ResultBar name={`v${c.raw_version} raw`} r={c.raw} />
      <ResultBar name={`v${c.curated_version} curated`} r={c.curated} />
      <p style={{ marginTop: 6 }}>
        {clear ? "The trials support a real difference" : "The trials do not settle it yet"}: the true change is likely between {signed(c.low)} and {signed(c.high)} points (Fisher p = {c.p.toFixed(2)}).
        {!clear && " More trials per version would narrow this."}
      </p>
      {c.same_setup === false && <p className="fail" style={{ marginTop: 6 }}>These policies were trained with a different batch size or seed, so part of the difference may come from training, not the data.</p>}
      {c.same_setup === null && <p className="muted" style={{ marginTop: 6 }}>Some trials are not linked to a training run, so batch size and seed can&apos;t be compared.</p>}
    </div>
  );
}

function ReceiptCard({ r }: { r: Receipt }) {
  const measured = r.versions.filter((v) => v.results.length);
  return (
    <div className="card">
      <h2 className="mono">{r.name}</h2>
      {r.comparisons.map((c, i) => <Compare key={i} c={c} />)}
      {!r.comparisons.length && (
        <>
          <p className="muted">
            {!measured.length ? "No robot trials yet. Train on the raw and the curated version, then run 20 trials with each."
              : "To compare, both the raw and a curated version need trials with the same policy and training steps."}
          </p>
          {measured.flatMap((v) => v.results.map((x, i) => <ResultBar key={`${v.version}-${i}`} name={`v${v.version} ${v.kind}`} r={x} />))}
        </>
      )}
    </div>
  );
}

function Evals() {
  const runId = useSearchParams().get("run");
  const receipts = useApi<Receipt[]>("/receipts");
  const evals = useApi<EvalRun[]>("/evals");
  const datasets = useApi<DatasetSummary[]>("/datasets");
  const runs = useApi<TrainRun[]>("/train-runs");
  const [error, setError] = useState("");
  const from = runs.data?.find((r) => r.id === Number(runId));
  const reload = () => Promise.all([receipts.reload(), evals.reload()]);

  async function submit(el: HTMLFormElement) {
    const f = new FormData(el);
    const dataset = Number(f.get("dataset"));
    setError("");
    try {
      await api("/evals", "POST", {
        dataset_id: dataset, train_run_id: from?.dataset_id === dataset ? from.id : null, train_steps: Number(f.get("steps")),
        trials: Number(f.get("trials")), successes: Number(f.get("successes")), notes: f.get("notes"),
      });
      el.reset();
      await reload();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <div className="split">
      <div className="stack">
        <ErrorNote>{receipts.error}</ErrorNote>
        {receipts.data?.map((r) => <ReceiptCard key={r.name} r={r} />)}
        {!!evals.data?.length && (
          <section className="card table">
            <header><h2>All recorded trials</h2></header>
            <div className="scroll"><table>
              <thead><tr><th>Dataset</th><th>Steps</th><th>Result</th><th>Date</th><th>Notes</th><th /></tr></thead>
              <tbody>{evals.data.map((e) => (
                <tr key={e.id}>
                  <td>{e.dataset.name} v{e.dataset.version}</td>
                  <td className="num">{e.train_steps.toLocaleString("en")}</td>
                  <td className="num">{e.successes}/{e.trials}</td>
                  <td>{new Date(e.date).toLocaleDateString("en-GB")}</td>
                  <td>{e.notes}</td>
                  <td><button className="small" onClick={() => api(`/evals/${e.id}`, "DELETE").then(reload, (x: Error) => setError(x.message))}>Remove</button></td>
                </tr>
              ))}</tbody>
            </table></div>
          </section>
        )}
      </div>
      <div className="card">
        <h2>Record trials</h2>
        <form key={`${from?.id}-${datasets.data?.length}`} onSubmit={(e) => { e.preventDefault(); void submit(e.currentTarget); }}>
          <label>Trained on
            <select name="dataset" defaultValue={from?.dataset_id ?? ""} required>
              <option value="" disabled>Choose one</option>
              {datasets.data?.filter((d) => d.source === "teleop").map((d) => <option key={d.id} value={d.id}>{d.name} v{d.version} ({d.kind})</option>)}
            </select>
          </label>
          <label>Training steps<input name="steps" type="number" min={1} defaultValue={from?.steps ?? 50000} required /></label>
          <div className="fields">
            <label>Successes<input name="successes" type="number" min={0} required /></label>
            <label>Trials<input name="trials" type="number" min={1} defaultValue={50} required /></label>
          </div>
          <label>Notes<input name="notes" placeholder="Object positions, lighting, checkpoint" /></label>
          <button className="primary">Save result</button>
          <ErrorNote>{error}</ErrorNote>
        </form>
      </div>
    </div>
  );
}

export default function EvalsPage() {
  return (
    <>
      <div className="head"><div><h1>Eval runs</h1><p>Did curating the data raise task success on the robot?</p></div></div>
      <Suspense><Evals /></Suspense>
    </>
  );
}
