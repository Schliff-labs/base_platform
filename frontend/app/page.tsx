"use client";

import { useRouter } from "next/navigation";
import Link from "next/link";
import { useState } from "react";
import { ErrorNote, Flag, Progress } from "@/components/ui";
import { api, finishJob, minutes, useApi, type DatasetSummary, type Job } from "@/lib/api";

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
    <div className="panel">
      <h2>Add recordings</h2>
      <form onSubmit={(e) => { e.preventDefault(); void submit(new FormData(e.currentTarget)); }}>
        <div className="row">
          <button type="button" aria-pressed={source === "teleop"} onClick={() => setSource("teleop")}>Robot demos</button>
          <button type="button" aria-pressed={source === "egocentric"} onClick={() => setSource("egocentric")}>Egocentric video</button>
        </div>
        {source === "teleop" ? (
          <label>LeRobot dataset folder
            <input name="path" required placeholder="~/.cache/huggingface/lerobot/you/my_task" />
            <small>The folder lerobot-record wrote. It is copied, never changed.</small>
          </label>
        ) : (
          <label>Video files<input name="files" type="file" accept="video/*" multiple required /></label>
        )}
        <label>Name<input name="name" required maxLength={80} placeholder="lego_in_box" /></label>
        <label>Task sentence<input name="task" placeholder={source === "teleop" ? "Taken from the recording if empty" : "Tighten the pipe fitting"} /></label>
        <label className="check"><input type="checkbox" name="consent" />Everyone recorded agreed to this use. Without it, nothing can be exported.</label>
        <button className="primary" disabled={!!busy}>{busy ? `${busy}…` : "Add"}</button>
        <ErrorNote>{error}</ErrorNote>
      </form>
    </div>
  );
}

export default function Home() {
  const { data, error } = useApi<DatasetSummary[]>("/datasets");
  const router = useRouter();
  return (
    <>
      <h1>Datasets</h1>
      <ErrorNote>{error}</ErrorNote>
      <div className="split" style={{ marginTop: 20 }}>
        <div className="panel scroll">
          {data?.length === 0 && <p className="muted">No datasets yet. Add a LeRobot recording to start.</p>}
          {!!data?.length && (
            <table>
              <thead><tr><th>Dataset</th><th>Episodes</th><th>Length</th><th>Reviewed</th><th>Quality flags</th></tr></thead>
              <tbody>
                {data.map((d) => (
                  <tr key={d.id} className="link" onClick={() => router.push(`/datasets/${d.id}`)}>
                    <td>
                      <Link href={`/datasets/${d.id}`}>{d.name}</Link> <span className="badge">v{d.version} {d.kind}</span>
                      <br /><small>{d.task}</small>
                    </td>
                    <td className="num">{d.episodes}</td>
                    <td className="num">{minutes(d.duration_s)}</td>
                    <td style={{ minWidth: 110 }}>
                      <Progress value={(d.status.kept + d.status.rejected) / d.episodes} label={`${d.status.kept} kept, ${d.status.rejected} rejected`} />
                    </td>
                    <td>
                      <div className="row">
                        {Object.entries(d.flags).map(([f, n]) => <Flag key={f} name={f} count={n} />)}
                        {!d.checked ? <span className="muted">not checked</span> : !d.flagged && <span className="muted">none</span>}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
        <AddDataset />
      </div>
    </>
  );
}
