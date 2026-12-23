"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ErrorNote, Meter } from "@/components/ui";
import { api, finishJob, minutes, plural, useApi, type DatasetSummary, type Job } from "@/lib/api";

function AddDataset() {
  const router = useRouter();
  const [source, setSource] = useState<"teleop" | "egocentric">("teleop");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  async function submit(form: FormData) {
    setError("");
    setBusy(source === "teleop" ? "Importing" : "Uploading");
    try {
      let id: number;
      if (source === "teleop") {
        const job = await api<Job>("/datasets/import", "POST", {
          path: form.get("path"), name: form.get("name"), task: form.get("task"), consent: form.get("consent") === "on",
        });
        id = (await finishJob(job, (j) => setBusy(j.message || "Importing"))).result.dataset_id;
      } else {
        form.set("consent", form.get("consent") === "on" ? "true" : "false");
        id = (await api<{ dataset_id: number }>("/datasets/upload", "POST", form)).dataset_id;
      }
      router.push(`/datasets/${id}`);
    } catch (e) {
      setError((e as Error).message);
      setBusy("");
    }
  }

  return (
    <section className="card">
      <h2>Add recordings</h2>
      <form onSubmit={(e) => { e.preventDefault(); void submit(new FormData(e.currentTarget)); }}>
        <div className="tabs" style={{ justifySelf: "start" }}>
          <button type="button" aria-pressed={source === "teleop"} onClick={() => setSource("teleop")}>Teleop</button>
          <button type="button" aria-pressed={source === "egocentric"} onClick={() => setSource("egocentric")}>Egocentric video</button>
        </div>
        {source === "teleop" ? (
          <label>LeRobot dataset folder
            <input name="path" required placeholder="~/.cache/huggingface/lerobot/you/my_task" />
            <small>The folder lerobot-record wrote. It is copied, never changed.</small>
          </label>
        ) : (
          <label>Video files<input name="files" type="file" accept="video/*" multiple required />
            <small>Sound, location and device details are removed before a video is stored. Faces are not blurred.</small>
          </label>
        )}
        <label>Name<input name="name" required maxLength={80} placeholder="screw_pick" /></label>
        <label>Task sentence<input name="task" placeholder={source === "teleop" ? "Taken from the recording if empty" : "Tighten the pipe fitting"} /></label>
        <label className="check"><input type="checkbox" name="consent" />Everyone recorded agreed to this use. Without it, nothing can be exported.</label>
        <button className="primary" disabled={!!busy}>{busy ? `${busy}…` : "Add"}</button>
        <ErrorNote>{error}</ErrorNote>
      </form>
    </section>
  );
}

export default function Home() {
  const { data, error } = useApi<DatasetSummary[]>("/datasets");
  const router = useRouter();
  return (
    <>
      <div className="head"><h1>Datasets</h1></div>
      <ErrorNote>{error}</ErrorNote>
      <div className="split">
        <section className="card table">
          {data?.length === 0 && <p className="empty">No datasets yet. Add a LeRobot recording to start.</p>}
          {!!data?.length && (
            <div className="scroll">
              <table>
                <thead><tr><th>Dataset</th><th>Version</th><th>Episodes</th><th>Length</th><th>QA pass rate</th><th>To review</th></tr></thead>
                <tbody>
                  {data.map((d) => (
                    <tr key={d.id} className="link" onClick={() => router.push(`/datasets/${d.id}`)}>
                      <td style={{ overflowWrap: "anywhere" }}><Link className="mono" href={`/datasets/${d.id}`}>{d.name}</Link><br /><small>{d.task}</small></td>
                      <td style={{ whiteSpace: "nowrap" }}>v{d.version} {d.kind}</td>
                      <td className="num">{d.episodes}</td>
                      <td className="num" style={{ whiteSpace: "nowrap" }}>{minutes(d.duration_s)}</td>
                      <td>{d.checked ? <div className="score num"><Meter value={1 - d.flagged / d.checked} label="QA pass rate" />{Math.round((1 - d.flagged / d.checked) * 100)}%</div> : <span className="muted">not checked</span>}</td>
                      <td className="num">{d.kind === "raw" ? d.status.new || "—" : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {!!data?.length && <p className="empty" style={{ padding: "10px 16px", borderTop: "1px solid var(--line)" }}><small>{plural(data.reduce((n, d) => n + (d.kind === "raw" ? d.episodes : 0), 0), "raw episode")}</small></p>}
        </section>
        <AddDataset />
      </div>
    </>
  );
}
