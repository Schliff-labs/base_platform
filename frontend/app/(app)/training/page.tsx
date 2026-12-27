"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { LineChart } from "@/components/LineChart";
import { PushMap } from "@/components/PushMap";
import { ErrorNote, Meter } from "@/components/ui";
import { api, useApi, type DatasetSummary, type TrainRun, type TrainRunDetail, type VirtualTest } from "@/lib/api";

const TONE: Record<string, string> = { done: "lime", failed: "fail", running: "", stopped: "muted", interrupted: "muted" };
const RunStatus = ({ status }: { status: string }) => <span className={TONE[status]}>{status[0].toUpperCase() + status.slice(1)}</span>;

function StartForm({ onStarted }: { onStarted: (id: number) => void }) {
  const preset = useSearchParams().get("dataset") ?? "";
  const { data } = useApi<DatasetSummary[]>("/datasets");
  const [error, setError] = useState("");
  const [picked, setPicked] = useState(preset);
  const options = data?.filter((d) => d.source === "teleop" || d.pushes) ?? [];
  const push = !!options.find((d) => String(d.id) === picked)?.pushes;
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
    <div className="card">
      <h2>{push ? "Train a push policy" : "Train an ACT policy"}</h2>
      <form onSubmit={(e) => { e.preventDefault(); void submit(new FormData(e.currentTarget)); }}>
        <label>Dataset version
          <select name="dataset" value={options.length ? picked : ""} onChange={(e) => setPicked(e.target.value)} required>
            <option value="" disabled>Choose one</option>
            {options.map((d) => <option key={d.id} value={d.id}>{d.name} v{d.version} ({d.kind}, {d.episodes} episodes)</option>)}
          </select>
        </label>
        <div className="fields" key={String(push)}>
          <label>Steps<input name="steps" type="number" min={1} defaultValue={push ? 3000 : 50000} required /></label>
          <label>Batch<input name="batch" type="number" min={1} max={256} defaultValue={push ? 256 : 8} required /></label>
          <label>Seed<input name="seed" type="number" defaultValue={1000} required /></label>
        </div>
        <small>{push
          ? "Learns from the paths found in your videos. Takes less than a minute on a laptop."
          : "For a fair comparison, train the raw and the curated version with the same steps, batch and seed. 2,000 steps is enough to see that a dataset trains."}</small>
        <button className="primary">Start training</button>
        <ErrorNote>{error}</ErrorNote>
      </form>
    </div>
  );
}

function VirtualTable({ t }: { t: VirtualTest }) {
  return (
    <section>
      <h3>Test on a virtual table</h3>
      <div className="pushes">
        <PushMap label="Paths of 40 virtual pushes" cards={t.cards} note={t.note}
          paths={t.paths.map((p, i) => ({ name: `Trial ${i + 1}: ${p.on_note ? "on the note" : "missed"}`, points: p.points, color: p.on_note ? "var(--lime)" : "var(--red)" }))} />
        <div>
          <p className="figure num">{t.on_note} of {t.trials}<small> ended on the note</small></p>
          <p className="muted">{t.untrained_on_note} of {t.trials} without training. The middle result was {t.median_cm.toFixed(1)} cm from the centre. The map shows the first {t.paths.length}: lime ended on the note, red missed.</p>
          <p className="muted" style={{ marginTop: 10 }}>This is much easier than a real table. It shows that the policy learned to steer, not that the robot will succeed.</p>
        </div>
      </div>
    </section>
  );
}

function RunDetail({ id }: { id: number }) {
  const { data: r, error, reload } = useApi<TrainRunDetail>(`/train-runs/${id}`, (d) => (d && d.status !== "running" ? undefined : 2000));
  const [problem, setProblem] = useState("");
  if (!r) return <ErrorNote>{error}</ErrorNote>;
  return (
    <div className="card">
      <div className="head" style={{ marginBottom: 14 }}>
        <div><h2>Run {r.id} · <Link href={`/datasets/${r.dataset.id}`}>{r.dataset.name} v{r.dataset.version}</Link></h2><RunStatus status={r.status} /></div>
        {r.status === "running" && <button onClick={() => api(`/train-runs/${id}/stop`, "POST").then(reload, (e: Error) => setProblem(e.message))}>Stop</button>}
      </div>
      <Meter tone="lime" value={r.step / r.steps} label="Training progress" />
      <p className="muted num" style={{ margin: "8px 0 14px" }}>Step {r.step.toLocaleString("en")} of {r.steps.toLocaleString("en")} · batch {r.batch_size} · seed {r.seed} · {r.device}</p>
      <ErrorNote>{problem || error || (r.status === "failed" && r.error)}</ErrorNote>
      {r.virtual_test && <VirtualTable t={r.virtual_test} />}
      <h3>Training loss (log scale)</h3>
      <LineChart label="Training loss by step" x={r.curve.map((p) => p.step)} series={[{ name: "loss", values: r.curve.map((p) => p.loss), color: "var(--lime)" }]} log height={220} />
      <small>Falling loss shows the data trains. It does not show the robot succeeds: only trials do.</small>
      {r.rollout_command && (
        <section>
          <h3>{r.policy === "push" ? "Next: let the robot push. Run this in the backend folder" : "Next: 50 trials on the robot, from your LeRobot environment"}</h3>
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
    <div className="split">
      <div className="stack">
        <ErrorNote>{error}</ErrorNote>
        {data?.length === 0 && <div className="card empty">No training runs yet. Pick a dataset version to start one.</div>}
        {shown && <RunDetail key={shown} id={shown} />}
      </div>
      <div className="stack">
        <StartForm onStarted={(id) => { setPicked(id); void reload(); }} />
        {!!data?.length && (
          <section className="card table">
            <header><h2>Runs</h2></header>
            <table><tbody>
              {data.map((r) => (
                <tr key={r.id} className="link" aria-selected={r.id === shown} tabIndex={0} onKeyDown={(k) => { if (k.key === "Enter") setPicked(r.id); }} onClick={() => setPicked(r.id)}>
                  <td className="mono">{r.id}</td>
                  <td style={{ overflowWrap: "anywhere" }}>{r.dataset.name} v{r.dataset.version}{r.policy === "push" && " · push"}<br /><small className="num">{r.steps.toLocaleString("en")} steps</small></td>
                  <td><RunStatus status={r.status} /></td>
                </tr>
              ))}
            </tbody></table>
          </section>
        )}
      </div>
    </div>
  );
}

export default function TrainingPage() {
  return <><div className="head"><h1>Training</h1></div><Suspense><Training /></Suspense></>;
}
