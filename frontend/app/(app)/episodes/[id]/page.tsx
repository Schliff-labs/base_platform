"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { LineChart } from "@/components/LineChart";
import { QaChecks } from "@/components/QaChecks";
import { TaskInput } from "@/components/TaskInput";
import { ErrorNote, SegmentBar, StatusText } from "@/components/ui";
import { LABELS, api, cameraName, episodeName, human, useApi, type EpisodeDetail, type Label, type Segment, type Status } from "@/lib/api";

const jointName = (n: string) => human(n.replace(/\.pos$/, ""));

function SegmentEditor({ ep, time, onSaved }: { ep: EpisodeDetail; time: number; onSaved: () => void }) {
  const [draft, setDraft] = useState<Segment[]>(ep.segments);
  const [error, setError] = useState("");
  const dirty = JSON.stringify(draft) !== JSON.stringify(ep.segments);
  const set = (i: number, patch: Partial<Segment>) => setDraft(draft.map((s, k) => (k === i ? { ...s, ...patch } : s)));

  function add() {
    const last = draft.at(-1);
    const start = last ? last.t_end : 0;
    const end = time > start ? time : ep.duration_s;
    const next = last ? LABELS[Math.min(LABELS.indexOf(last.label) + 1, LABELS.length - 1)] : "reach";
    if (end - start < 0.05) return setError("The labels already reach the end. Shorten one first.");
    setError("");
    setDraft([...draft, { t_start: +start.toFixed(2), t_end: +end.toFixed(2), label: next, text: "" }]);
  }
  async function save() {
    try {
      await api(`/episodes/${ep.id}/segments`, "PUT", draft.map(({ t_start, t_end, label, text }) => ({ t_start, t_end, label, text })));
      setError("");
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <section className="card">
      <h2>Edit labels</h2>
      {draft.map((s, i) => (
        <div className="segedit" key={i}>
          <select aria-label="Label" value={s.label} onChange={(e) => set(i, { label: e.target.value as Label })}>
            {LABELS.map((l) => <option key={l}>{l}</option>)}
          </select>
          <input aria-label="Start (s)" type="number" step="0.05" min={0} value={s.t_start} onChange={(e) => set(i, { t_start: +e.target.value })} />
          <input aria-label="End (s)" type="number" step="0.05" min={0} value={s.t_end} onChange={(e) => set(i, { t_end: +e.target.value })} />
          <button className="small" aria-label={`Remove ${s.label}`} onClick={() => setDraft(draft.filter((_, k) => k !== i))}>✕</button>
        </div>
      ))}
      {!draft.length && <p className="muted" style={{ marginBottom: 8 }}>No labels yet.</p>}
      <div className="row">
        <button className="small" onClick={add}>Add up to playhead</button>
        {dirty && <button className="small primary" onClick={save}>Save labels</button>}
        {dirty && <button className="small" onClick={() => setDraft(ep.segments)}>Undo</button>}
      </div>
      {error && <p className="fail" style={{ marginTop: 8 }}>{error}</p>}
    </section>
  );
}

export default function EpisodePage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data: ep, error, reload } = useApi<EpisodeDetail>(`/episodes/${id}`);
  const videos = useRef<(HTMLVideoElement | null)[]>([]);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [problem, setProblem] = useState("");
  const editable = ep?.dataset.kind === "raw";

  // The first camera is the clock; the others follow it.
  useEffect(() => {
    if (!playing) return;
    let frame = 0;
    const tick = () => {
      const [main, ...rest] = videos.current;
      if (main) {
        setTime(main.currentTime);
        for (const v of rest) if (v && Math.abs(v.currentTime - main.currentTime) > 0.1) v.currentTime = main.currentTime;
      }
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing]);

  const toggle = useCallback(() => {
    const main = videos.current[0];
    if (!main) return;
    const play = main.paused;
    for (const v of videos.current) if (play) v?.play().catch(() => {}); else v?.pause();
  }, []);
  const seek = (t: number) => {
    for (const v of videos.current) if (v) v.currentTime = t;
    setTime(t);
  };
  const patch = useCallback(async (body: Partial<EpisodeDetail>) => {
    try {
      await api(`/episodes/${id}`, "PATCH", body);
      setProblem("");
      await reload();
      return true;
    } catch (e) {
      setProblem((e as Error).message);
      return false;
    }
  }, [id, reload]);
  const go = useCallback((to: number | null | undefined) => { if (to) router.push(`/episodes/${to}`); }, [router]);
  const decide = useCallback(async (status: Status) => { if (await patch({ status })) go(ep?.next_id); }, [patch, go, ep?.next_id]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, select, textarea, video") || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === " " && !(e.target as HTMLElement).closest("button, a")) { e.preventDefault(); toggle(); }
      else if (e.key === "k" && editable) void decide("kept");
      else if (e.key === "r" && editable) void decide("rejected");
      else if (e.key === "ArrowRight") go(ep?.next_id);
      else if (e.key === "ArrowLeft") go(ep?.prev_id);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggle, decide, go, ep, editable]);

  if (!ep) return <ErrorNote>{error}</ErrorNote>;
  const sig = ep.signals;
  const g = sig ? sig.names.findIndex((n) => n.toLowerCase().includes("gripper")) : -1;
  const arm = sig?.names.map((n, i) => ({ n, i })).filter(({ i }) => i !== g).slice(0, 6) ?? [];

  return (
    <>
      <p className="crumbs"><Link href="/datasets">Datasets</Link> / <Link href={`/datasets/${ep.dataset.id}`}>{ep.dataset.name} v{ep.dataset.version}</Link> / {episodeName(ep)}</p>
      <div className="head">
        <div className="row"><h1 className="mono">{episodeName(ep)}</h1><StatusText status={ep.status} /></div>
        <div className="row">
          <button disabled={!ep.prev_id} title="Shortcut: left arrow" onClick={() => go(ep.prev_id)}>Previous</button>
          <button disabled={!ep.next_id} title="Shortcut: right arrow" onClick={() => go(ep.next_id)}>Next</button>
          {editable && <button title="Shortcut: R" onClick={() => decide("rejected")}>Reject</button>}
          {editable && <button className="light" title="Shortcut: K" onClick={() => decide("kept")}>Keep</button>}
        </div>
      </div>
      <ErrorNote>{problem || error}</ErrorNote>

      <div className="split">
        <section className="card">
          <div className="videos">
            {ep.cameras.map((c, i) => (
              <figure key={`${ep.id}-${c}`}>
                <div className="player">
                  <video
                    ref={(el) => { videos.current[i] = el; }} src={`/api/episodes/${ep.id}/video/${c}`}
                    muted playsInline preload="auto" onClick={toggle}
                    onPlay={i ? undefined : () => setPlaying(true)} onPause={i ? undefined : () => setPlaying(false)}
                    onLoadedMetadata={i ? undefined : () => setTime(0)}
                    onError={() => setProblem(`The ${cameraName(c)} video could not be loaded`)}
                  />
                </div>
                <figcaption><small>{cameraName(c)} cam</small></figcaption>
              </figure>
            ))}
          </div>
          <div className="playbar">
            <button className="small" onClick={toggle}>{playing ? "Pause" : "Play"}</button>
            <span className="mono muted">{time.toFixed(1)} / {ep.duration_s.toFixed(1)} s</span>
          </div>
          <div style={{ margin: "0 12px 0 44px" }}><SegmentBar segments={ep.segments} duration={ep.duration_s} time={time} onSeek={seek} /></div>
          {sig?.state && g >= 0 && (
            <>
              <h3>Gripper opening. Where measured stays above commanded, the jaws are closed on an object.</h3>
              <LineChart label="Gripper opening, measured and commanded" x={sig.t} xUnit=" s" cursor={time} onSeek={seek}
                series={[{ name: "measured", values: sig.state[g], color: "var(--lime)" }, ...(sig.action ? [{ name: "commanded", values: sig.action[g], color: "#8b8f9a" }] : [])]} />
            </>
          )}
          {sig?.state && (
            <>
              <h3>Arm joints, measured</h3>
              <LineChart label="Arm joint positions" x={sig.t} xUnit=" s" cursor={time} onSeek={seek} height={200}
                series={arm.map(({ n, i }) => ({ name: jointName(n), values: sig.state![i] }))} />
            </>
          )}
        </section>

        <div className="stack">
          <section className="card">
            <h2>QA checks</h2>
            <QaChecks qa={ep.qa} />
            <h3>Task sentence</h3>
            <TaskInput ep={ep} onSaved={reload} onError={setProblem} />
            <label className="check" style={{ marginTop: 12 }}>
              <input type="checkbox" checked={ep.consent} disabled={!editable} onChange={(e) => patch({ consent: e.target.checked })} />Consent on record
            </label>
          </section>
          {editable && <SegmentEditor key={`${ep.id}-${ep.segments.map((s) => s.id).join()}`} ep={ep} time={time} onSaved={reload} />}
        </div>
      </div>
    </>
  );
}
