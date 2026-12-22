"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { LineChart } from "@/components/LineChart";
import { ErrorNote, Progress, StatusBadge } from "@/components/ui";
import { api, useApi, type DatasetSummary, type TrainRun, type TrainRunDetail } from "@/lib/api";

function StartForm({ onStarted }: { onStarted: (id: number) => void }) {
  const preset = useSearchParams().get("dataset") ?? "";
  const { data } = useApi<DatasetSummary[]>("/datasets");
  const [error, setError] = useState("");
  const options = data?.filter((d) => d.source === "teleop") ?? [];
  async function submit(form: FormData) {
    setError("");
    try {
      const run = await api<TrainRun>("/train-runs", "POST", {
        dataset_id: Number(form.get("dataset")), steps: Number(form.get("steps")),
        batch_size: Number(form.get("batch")), seed: Number(form.get("seed")),
      });
      onStarted(run.id);
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <div className="panel">
      <h2>Train an ACT policy</h2>
      <form onSubmit={(e) => { e.preventDefault(); void submit(new FormData(e.currentTarget)); }}>
        <label>Dataset version
          <select name="dataset" key={options.length} defaultValue={preset} required>
            <option value="" disabled>Choose one</option>
            {options.map((d) => <option key={d.id} value={d.id}>{d.name} v{d.version} ({d.kind}, {d.episodes} episodes)</option>)}
          </select>
        </label>
        <div className="fields">
          <label>Steps<input name="steps" type="number" min={1} defaultValue={50000} required /></label>
          <label>Batch<input name="batch" type="number" min={1} max={256} defaultValue={8} required /></label>
          <label>Seed<input name="seed" type="number" defaultValue={1000} required /></label>
        </div>
        <small>For a fair comparison, train the raw and the curated version with the same steps, batch and seed. 2,000 steps is enough to see that a dataset trains.</small>
        <button className="primary">Start training</button>
        <ErrorNote>{error}</ErrorNote>
      </form>
    </div>
  );
}

function RunDetail({ id }: { id: number }) {
  const { data: r, error, reload } = useApi<TrainRunDetail>(`/train-runs/${id}`, (d) => (d && d.status !== "running" ? undefined : 2000));
  const [problem, setProblem] = useState("");
  if (!r) return <ErrorNote>{error}</ErrorNote>;
  return (
    <div className="panel">
      <div className="head">
        <h2>Run {r.id}: <Link href={`/datasets/${r.dataset.id}`}>{r.dataset.name} v{r.dataset.version}</Link> <StatusBadge status={r.status} /></h2>
        {r.status === "running" && <button onClick={() => api(`/train-runs/${id}/stop`, "POST").then(reload, (e: Error) => setProblem(e.message))}>Stop</button>}
      </div>
      <Progress value={r.step / r.steps} label={`Step ${r.step.toLocaleString("en")} of ${r.steps.toLocaleString("en")}, batch ${r.batch_size}, seed ${r.seed}, ${r.device}`} />
      <ErrorNote>{problem || error || (r.status === "failed" && r.error)}</ErrorNote>
      <h3>Training loss (log scale)</h3>
      <LineChart label="Training loss by step" x={r.curve.map((p) => p.step)} series={[{ name: "loss", values: r.curve.map((p) => p.loss) }]} log height={220} />
      <small>Falling loss shows the data trains. It does not show the robot succeeds: only trials do.</small>
      {r.rollout_command && (
        <section>
          <h3>Next: 20 trials on the robot</h3>
          <pre>{r.rollout_command}</pre>
          <p style={{ marginTop: 10 }}><Link className="button" href={`/evals?run=${r.id}`}>Enter the result</Link></p>
        </section>
      )}
      <details style={{ marginTop: 16 }}><summary>Loss values</summary>
        <div className="scroll" style={{ maxHeight: 240 }}><table><thead><tr><th>Step</th><th>Loss</th></tr></thead>
          <tbody>{r.curve.map((p) => <tr key={p.step}><td className="num">{p.step}</td><td className="num">{p.loss}</td></tr>)}</tbody></table></div>
      </details>
      <details style={{ marginTop: 8 }}><summary>Log</summary><pre>{r.log.join("\n")}</pre></details>
    </div>
  );
}

function Training() {
  const { data, error, reload } = useApi<TrainRun[]>("/train-runs", 5000);
  const [picked, setPicked] = useState<number | null>(null);
  const shown = picked ?? data?.[0]?.id;
  return (
    <div className="split" style={{ marginTop: 20 }}>
      <div>
        <ErrorNote>{error}</ErrorNote>
        {data?.length === 0 && <div className="panel muted">No training runs yet.</div>}
        {shown && <RunDetail key={shown} id={shown} />}
      </div>
      <div>
        <StartForm onStarted={(id) => { setPicked(id); void reload(); }} />
        {!!data?.length && (
          <div className="panel scroll">
            <h2>Runs</h2>
            <table><tbody>
              {data.map((r) => (
                <tr key={r.id} className="link" onClick={() => setPicked(r.id)}>
                  <td><button className="small" aria-pressed={r.id === shown}>{r.id}</button></td>
                  <td>{r.dataset.name} v{r.dataset.version}<br /><small className="num">{r.steps.toLocaleString("en")} steps</small> <StatusBadge status={r.status} /></td>
                </tr>
              ))}
            </tbody></table>
          </div>
        )}
      </div>
    </div>
  );
}

export default function TrainingPage() {
  return <><h1>Training</h1><Suspense><Training /></Suspense></>;
}
