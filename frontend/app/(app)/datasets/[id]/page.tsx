"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { EpisodeBrowser } from "@/components/EpisodeBrowser";
import { Pushes } from "@/components/Pushes";
import { RecordedBy } from "@/components/RecordedBy";
import { RecordingDetails } from "@/components/RecordingDetails";
import { ErrorNote, Meter } from "@/components/ui";
import { api, cameraName, finishJob, human, pct, plural, useApi, type DatasetDetail, type EpisodeRow, type Job, type Receipt } from "@/lib/api";

const mins = (s: number) => (s / 60).toFixed(1);

function ReceiptCard({ d }: { d: DatasetDetail }) {
  const { data } = useApi<Receipt[]>("/receipts");
  const all = data?.find((r) => r.name === d.name)?.comparisons ?? [];
  const c = d.kind === "curated" ? all.filter((x) => x.curated_version === d.version).at(-1) : all.at(-1);
  if (!c) {
    return (
      <Link href="/evals" className="card">
        Receipt · robot success
        <p className="figure">—</p>
        {d.source === "teleop" ? "Needs robot trials on raw and curated" : "Not available for video"}
      </Link>
    );
  }
  const same = c.raw.trials === c.curated.trials;
  return (
    <Link href="/evals" className="card on">
      Receipt · robot success
      <p className="figure num">{same ? <>{c.raw.successes} → {c.curated.successes}<small> / {c.raw.trials}</small></> : <>{pct(c.raw.rate)} → {pct(c.curated.rate)}</>}</p>
      v{c.raw_version} raw vs v{c.curated_version} curated · {c.raw.policy.toUpperCase()}{same && ` · ${c.raw.trials} trials`}
    </Link>
  );
}

export default function DatasetPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const ds = useApi<DatasetDetail>(`/datasets/${id}`);
  const eps = useApi<EpisodeRow[]>(`/datasets/${id}/episodes`);
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState("");
  const d = ds.data;
  if (!d) return <ErrorNote>{ds.error}</ErrorNote>;

  const reload = () => Promise.all([ds.reload(), eps.reload()]);
  async function start(path: string, body?: unknown, then?: (job: Job) => void) {
    setError("");
    try {
      const submitted = await api<Job>(`/datasets/${id}${path}`, "POST", body);
      setJob(submitted);
      const done = await finishJob(submitted, setJob);
      await reload();
      then?.(done);
    } catch (e) {
      setError((e as Error).message);
    }
    setJob(null);
  }
  const raw = d.kind === "raw";
  const robot = d.source === "teleop";
  const busy = !!job;
  const base = d.parent ?? d; // a curated version is described against what it came from
  const ready = d.modules.every((m) => m.done);
  const exported = d.versions.length > 1;

  function exportKept() {
    // No check finds faces, so first-person video only leaves with a person's word for it.
    if (!robot && !window.confirm("Have you watched every kept video, and is no recognisable face in any of them? This is written into the dataset.")) return;
    void start("/export", robot ? undefined : { no_faces: true }, (j) => router.push(`/datasets/${j.result.dataset_id}`));
  }

  return (
    <>
      <p className="crumbs"><Link href="/datasets">Datasets</Link> / {d.name}</p>
      <div className="head">
        <div>
          <div className="row">
            <h1>{d.name}</h1>
            {d.versions.map((v) => <Link key={v.id} className="pill" aria-current={v.id === d.id ? "page" : undefined} href={`/datasets/${v.id}`}>v{v.version} {v.kind}</Link>)}
          </div>
          <p>{[d.task, `${robot ? "teleop" : "egocentric"} + ${d.cameras.map(cameraName).join(", ")} cam`, robot && "LeRobot format"].filter(Boolean).join(" · ")}</p>
        </div>
        <div className="row">
          {raw ? (
            <>
              <button disabled={busy} onClick={() => start("/run", { stage: "all" })}>Run pipeline</button>
              <button className="primary" disabled={busy || !d.status.kept} title={d.status.kept ? undefined : "Keep at least one episode first"}
                onClick={exportKept}>{robot ? "Export to LeRobot" : "Export dataset"}</button>
            </>
          ) : robot && <Link className="button primary" href={`/training?dataset=${d.id}`}>Train on this version</Link>}
        </div>
      </div>
      <ErrorNote>{error || ds.error || eps.error}</ErrorNote>

      <div className="stats">
        <div className="card">Episodes<p className="figure num">{d.episodes}</p>{raw ? `${d.status.kept} kept · ${d.status.rejected} rejected` : `from ${base.episodes} raw`}</div>
        <div className="card">QA pass rate
          <p className="figure num">{base.checked ? pct(1 - base.flagged / base.checked) : "—"}</p>
          {base.checked ? <Meter value={1 - base.flagged / base.checked} label="QA pass rate" /> : "Run the pipeline to check"}
        </div>
        <div className="card">Data kept<p className="figure num">{mins(raw ? d.kept_s : d.duration_s)} min</p>of {mins(base.duration_s)} min raw</div>
        <ReceiptCard d={d} />
      </div>

      {raw && (
        <section className="card pipe" aria-label="Pipeline">
          <span>Pipeline</span>
          <ol>
            {d.modules.map((m) => {
              const running = job?.kind === "run" && job.message === m.name;
              return (
                <li key={m.name}>
                  <button className={`chip ${running ? "now" : m.done ? "done" : ""}`} disabled={busy} title={`Run only ${m.title}`} onClick={() => start("/run", { module: m.name })}>
                    {running ? <i className="dot on" /> : m.done && "✓ "}{m.title}
                  </button>
                </li>
              );
            })}
            <li>
              <Link className={`chip ${d.status.new ? (ready ? "now" : "") : "done"}`} href={`/review?dataset=${d.id}`}>
                {d.status.new ? <>{ready && <i className="dot on" />}Review · {d.status.new} left</> : "✓ Review"}
              </Link>
            </li>
            <li><Link className={`chip ${exported ? "done" : job?.kind === "export" ? "now" : ""}`} href="/exports">{exported && "✓ "}Export</Link></li>
          </ol>
          <Link href="/pipelines#add">+ Add module</Link>
          {job && job.kind !== "pushes" && <Meter tone="lime" value={job.total ? job.progress / job.total : 0} label={human(job.message || "Waiting")} />}
        </section>
      )}

      {raw && !robot && <Pushes datasetId={d.id} job={job} onTrack={() => start("/pushes")} />}
      {eps.data && <EpisodeBrowser rows={eps.data} reload={reload} empty="This dataset has no episodes." />}
      {raw && <RecordingDetails d={d} onSaved={ds.reload} />}
      {raw && d.source === "teleop" && <RecordedBy datasetId={d.id} />}
      {!raw && <p className="muted" style={{ marginTop: 16 }}>{plural(d.episodes, "episode")}, frozen at export. To change it, edit v{base.version} and export again. <code>{d.root}</code></p>}
    </>
  );
}
