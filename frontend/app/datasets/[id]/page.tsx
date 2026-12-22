"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { ErrorNote, Flag, Progress, SegmentStrip, StatusBadge, segmentColor } from "@/components/ui";
import { LABELS, api, finishJob, human, minutes, useApi, type DatasetDetail, type EpisodeRow, type Job, type Status } from "@/lib/api";

type Filter = "all" | "flagged" | Status;

export default function DatasetPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const ds = useApi<DatasetDetail>(`/datasets/${id}`);
  const eps = useApi<EpisodeRow[]>(`/datasets/${id}/episodes`);
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const d = ds.data;
  if (!d) return <ErrorNote>{ds.error}</ErrorNote>;

  const reload = () => Promise.all([ds.reload(), eps.reload()]);
  async function act(work: () => Promise<unknown>) {
    setError("");
    try {
      await work();
      await reload();
    } catch (e) {
      setError((e as Error).message);
    }
    setJob(null);
  }
  const start = async (path: string, body?: unknown) => {
    const submitted = await api<Job>(`/datasets/${id}${path}`, "POST", body);
    setJob(submitted);
    return finishJob(submitted, setJob);
  };
  const raw = d.kind === "raw";
  const robot = d.source === "teleop";
  const busy = !!job;
  const rows = (eps.data ?? []).filter((e) => filter === "all" || (filter === "flagged" ? e.flags.length > 0 : e.status === filter));
  const counts: [Filter, string, number][] = [
    ["all", "All", d.episodes], ["flagged", "Flagged", d.flagged], ["new", "Not reviewed", d.status.new],
    ["kept", "Kept", d.status.kept], ["rejected", "Rejected", d.status.rejected],
  ];

  return (
    <>
      <div className="head">
        <div>
          <h1>{d.name}</h1>
          <p className="muted">{d.task || "No task sentence"} · {d.episodes} episodes · {minutes(d.duration_s)} · {Math.round(d.fps)} fps{d.robot_type && ` · ${human(d.robot_type)}`}</p>
        </div>
        <div className="row" aria-label="Versions">
          {d.versions.map((v) => (
            <button key={v.id} aria-pressed={v.id === d.id} onClick={() => router.push(`/datasets/${v.id}`)}>v{v.version} {v.kind}</button>
          ))}
        </div>
      </div>

      {raw ? (
        <section>
          <ol className="steps">
            <li>
              <h3>1. Check quality</h3>
              <small>{d.checked ? `${d.flagged} of ${d.checked} episodes flagged` : "Blur, light, jerky motion, failed grasps"}</small>
              <button className={d.checked ? "" : "primary"} disabled={busy} onClick={() => act(() => start("/run", { stage: "qa" }))}>{d.checked ? "Run again" : "Run checks"}</button>
            </li>
            <li>
              <h3>2. Label steps</h3>
              <small>{!robot ? "Needs robot signals, so not available for video" : d.labelled ? `${d.labelled} episodes labelled` : "Drafts reach, grasp, move, place, release"}</small>
              <button disabled={busy || !robot} onClick={() => act(() => start("/run", { stage: "segment" }))}>{d.labelled ? "Run again" : "Draft labels"}</button>
            </li>
            <li>
              <h3>3. Review</h3>
              <small>{d.status.new ? `${d.status.new} left. Open an episode to decide, or accept the checks for the rest.` : `${d.status.kept} kept, ${d.status.rejected} rejected`}</small>
              <button disabled={busy || !d.checked || !d.status.new} onClick={() => act(() => api(`/datasets/${id}/apply-suggestions`, "POST"))}>Keep clean, reject flagged</button>
            </li>
            <li>
              <h3>4. Export</h3>
              <small>{robot ? `Writes ${d.status.kept} kept episodes as a new version` : "Needs robot actions, so not available for video"}</small>
              <button disabled={busy || !robot || !d.status.kept} onClick={() => act(async () => {
                const done = await start("/export");
                router.push(`/datasets/${done.result.dataset_id}`);
              })}>Export dataset</button>
            </li>
            <li>
              <h3>5. Train and test</h3>
              <small>{d.train_runs} training runs, {d.evals} robot results for this version</small>
              {robot && <Link className="button" href={`/training?dataset=${d.id}`}>Train baseline</Link>}
            </li>
          </ol>
          {job && <Progress value={job.total ? job.progress / job.total : 0} label={job.message ? `${human(job.message)}: ${job.progress} of ${job.total}` : "Waiting for the worker"} />}
        </section>
      ) : (
        <section className="panel head">
          <div>
            <h3>Curated version, frozen</h3>
            <small>LeRobot v3 dataset at <code>{d.root}</code></small>
          </div>
          <Link className="button" href={`/training?dataset=${d.id}`}>Train on this version</Link>
        </section>
      )}
      <ErrorNote>{error || ds.error || eps.error}</ErrorNote>

      <section>
        <div className="head" style={{ marginBottom: 12 }}>
          <div className="row">
            {counts.map(([key, label, n]) => <button key={key} className="small" aria-pressed={filter === key} onClick={() => setFilter(key)}>{label} {n}</button>)}
          </div>
          {d.labelled > 0 && (
            <ul className="legend" style={{ margin: 0 }}>
              {LABELS.map((l) => <li key={l}><span style={{ background: segmentColor(l) }} />{l}</li>)}
            </ul>
          )}
        </div>
        <div className="panel scroll">
          <table>
            <thead><tr><th>Episode</th><th>Length</th><th>Score</th><th>Flags</th><th>Steps</th><th>Decision</th></tr></thead>
            <tbody>
              {rows.map((e) => (
                <tr key={e.id} className="link" onClick={() => router.push(`/episodes/${e.id}`)}>
                  <td className="num"><Link href={`/episodes/${e.id}`}>{e.index}</Link></td>
                  <td className="num">{e.duration_s.toFixed(1)} s</td>
                  <td className="num">{e.score === null ? "–" : e.score.toFixed(2)}</td>
                  <td><div className="row">{e.flags.map((f) => <Flag key={f} name={f} />)}</div></td>
                  <td><SegmentStrip segments={e.segments} duration={e.duration_s} /></td>
                  <td><StatusBadge status={e.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
          {eps.data && !rows.length && <p className="muted">No episodes match this filter.</p>}
        </div>
      </section>
    </>
  );
}
