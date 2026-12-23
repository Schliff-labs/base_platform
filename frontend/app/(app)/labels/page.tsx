"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { ErrorNote } from "@/components/ui";
import { api, cameraName, episodeName, pct, useApi, type DatasetSummary, type NextLabel } from "@/lib/api";

const TARGET = 50;

/** Plays just the labelled stretch, over and over. */
function Clip({ src, from, to }: { src: string; from: number; to: number }) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const timer = setInterval(() => {
      const v = ref.current;
      if (v && (v.currentTime >= to || v.ended || v.currentTime < from - 0.1)) { v.currentTime = from; void v.play().catch(() => {}); }
    }, 40);
    return () => clearInterval(timer);
  }, [from, to]);
  return <div className="player"><video ref={ref} src={src} muted playsInline autoPlay onLoadedMetadata={(e) => { e.currentTarget.currentTime = from; }} /></div>;
}

function Checker({ dataset }: { dataset: number }) {
  const { data, error, reload } = useApi<NextLabel>(`/label-checks/next?dataset_id=${dataset}`);
  const [problem, setProblem] = useState("");
  const busy = useRef(false);
  const segment = data?.segment;
  const judge = useCallback(async (correct: boolean) => {
    if (!segment || busy.current) return;
    busy.current = true;
    try {
      await api("/label-checks", "POST", { segment_id: segment.id, correct });
      setProblem("");
      await reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
    busy.current = false;
  }, [segment, reload]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, select") || e.metaKey || e.ctrlKey || e.altKey || e.repeat) return;
      if (e.key === "y") void judge(true);
      if (e.key === "n") void judge(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [judge]);

  if (!data) return <ErrorNote>{error}</ErrorNote>;
  const a = data.accuracy;
  const ep = data.episode;
  return (
    <div className="split">
      <section className="card">
        <ErrorNote>{problem || error}</ErrorNote>
        {segment && ep ? (
          <>
            <div className="head" style={{ marginBottom: 14 }}>
              <h2>Is this “{segment.label}”?</h2>
              <Link className="muted" href={`/episodes/${ep.id}`}>{episodeName(ep)}, {segment.t_start.toFixed(1)}–{segment.t_end.toFixed(1)} s</Link>
            </div>
            <div className="videos">
              {data.cameras?.map((c) => <figure key={`${segment.id}-${c}`}><Clip src={`/api/episodes/${ep.id}/video/${c}`} from={segment.t_start} to={segment.t_end} /><figcaption><small>{cameraName(c)} cam</small></figcaption></figure>)}
            </div>
            <div className="decide"><button title="Shortcut: N" onClick={() => judge(false)}>No, wrong</button><button className="light" title="Shortcut: Y" onClick={() => judge(true)}>Yes, correct</button></div>
          </>
        ) : <p className="empty">{a ? "Every automatic label here has been checked." : "No automatic labels here. Run the pipeline on a robot dataset first."}</p>}
      </section>
      <section className="card">
        <h2>Result</h2>
        <p className="figure num">{a ? pct(a.share) : "—"}</p>
        <p className="muted">{a ? `${a.part} of ${a.whole} correct. The true rate is likely ${pct(a.low)}–${pct(a.high)}.` : "Nothing checked yet."}</p>
        <p style={{ marginTop: 12 }}>{a && a.whole >= TARGET ? `${TARGET} checked, enough for a first estimate.` : `${TARGET - (a?.whole ?? 0)} more to reach ${TARGET}.`}</p>
        <p className="muted" style={{ marginTop: 12 }}>Labels are picked at random. Count one as correct if the action matches and the start and end look right. Finish checking before you edit labels, or the result will look too good.</p>
      </section>
    </div>
  );
}

export default function LabelsPage() {
  const { data, error } = useApi<DatasetSummary[]>("/datasets");
  const [picked, setPicked] = useState<number | null>(null);
  const options = data?.filter((d) => d.kind === "raw" && d.labelled) ?? [];
  const dataset = picked ?? options[0]?.id;
  return (
    <>
      <div className="head"><div><h1>Label check</h1><p>How often are the automatic step labels right? Press Y or N.</p></div>
        {options.length > 1 && <select aria-label="Dataset" style={{ width: "auto" }} value={dataset} onChange={(e) => setPicked(Number(e.target.value))}>{options.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>}
      </div>
      <ErrorNote>{error}</ErrorNote>
      {dataset ? <Checker key={dataset} dataset={dataset} /> : data && <p className="card empty">No labelled datasets yet. Run the pipeline on one first.</p>}
    </>
  );
}
