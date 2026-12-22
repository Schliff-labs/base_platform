"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { QaChecks } from "@/components/QaChecks";
import { TaskInput } from "@/components/TaskInput";
import { ErrorNote, SegmentBar } from "@/components/ui";
import { api, cameraName, episodeName, useApi, type EpisodeDetail, type Status } from "@/lib/api";

function Player({ ep, time, onTime, video }: { ep: EpisodeDetail; time: number; onTime: (t: number) => void; video: React.RefObject<HTMLVideoElement | null> }) {
  const [camera, setCamera] = useState(ep.cameras[0]);
  const [playing, setPlaying] = useState(false);
  const [size, setSize] = useState("");
  const [failed, setFailed] = useState(false);
  return (
    <>
      <header>
        <h2 className="mono">{episodeName(ep)}</h2>
        <small className="num">{cameraName(camera)} cam{size && ` · ${size}`} · {Math.round(ep.fps)} fps</small>
      </header>
      <div className="player">
        <video ref={video} src={`/api/episodes/${ep.id}/video/${camera}`} muted playsInline preload="auto"
          onLoadedMetadata={(e) => { setSize(`${e.currentTarget.videoWidth}×${e.currentTarget.videoHeight}`); e.currentTarget.currentTime = time; }}
          onTimeUpdate={(e) => onTime(e.currentTarget.currentTime)} onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
          onClick={(e) => e.currentTarget.pause()} onError={() => setFailed(true)} />
        {!playing && !failed && (
          <button aria-label="Play" onClick={() => video.current?.play().catch(() => {})}>
            <svg width="12" height="14" viewBox="0 0 12 14" aria-hidden><path d="M1.5 1v12L11 7Z" fill="currentColor" /></svg>
          </button>
        )}
      </div>
      {failed && <p className="fail" style={{ marginTop: 8 }}>This video could not be loaded.</p>}
      {ep.cameras.length > 1 && (
        <div className="cams">
          {ep.cameras.map((c) => <button key={c} className="small" aria-pressed={c === camera} style={{ borderColor: c === camera ? "var(--muted)" : undefined }} onClick={() => { setFailed(false); setCamera(c); }}>{cameraName(c)}</button>)}
        </div>
      )}
    </>
  );
}

/** The selected episode, next to a table. K keeps, R rejects, space plays. */
export function Inspector({ id, onDecided }: { id: number; onDecided: (id: number) => void }) {
  const { data: ep, error, reload } = useApi<EpisodeDetail>(`/episodes/${id}`);
  const video = useRef<HTMLVideoElement>(null);
  const [time, setTime] = useState(0);
  const [problem, setProblem] = useState("");
  const editable = ep?.dataset.kind === "raw";

  const decide = useCallback(async (status: Status) => {
    try {
      await api(`/episodes/${id}`, "PATCH", { status });
      setProblem("");
      await reload();
      onDecided(id);
    } catch (e) {
      setProblem((e as Error).message);
    }
  }, [id, onDecided, reload]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const at = e.target as HTMLElement;
      if (at.closest("input, select, textarea") || e.metaKey || e.ctrlKey || e.altKey || e.repeat) return;
      if (e.key === " " && !at.closest("button, a")) {
        e.preventDefault();
        const v = video.current;
        if (v?.paused) v.play().catch(() => {});
        else v?.pause();
      } else if (editable && e.key === "k") void decide("kept");
      else if (editable && e.key === "r") void decide("rejected");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [decide, editable]);

  if (!ep) return <aside className="card inspector">{error ? <ErrorNote>{error}</ErrorNote> : <p className="muted">Loading…</p>}</aside>;
  const seek = (t: number) => { if (video.current) video.current.currentTime = t; setTime(t); };
  return (
    <aside className="card inspector" aria-label={`Episode ${episodeName(ep)}`}>
      <Player ep={ep} time={time} onTime={setTime} video={video} />
      <h3>Segments</h3>
      <SegmentBar segments={ep.segments} duration={ep.duration_s} time={time} onSeek={seek} />
      <div className="ends mono"><span>0.0 s</span>{!ep.segments.length && <span>no labels</span>}<span>{ep.duration_s.toFixed(1)} s</span></div>
      <h3>QA checks</h3>
      <QaChecks qa={ep.qa} />
      <h3>Task sentence</h3>
      <TaskInput ep={ep} onSaved={reload} onError={setProblem} />
      {editable && (
        <div className="decide">
          <button title="Shortcut: R" onClick={() => decide("rejected")}>{ep.status === "rejected" ? "Rejected" : "Reject"}</button>
          <button className="light" title="Shortcut: K" onClick={() => decide("kept")}>{ep.status === "kept" ? "Kept" : "Keep"}</button>
        </div>
      )}
      {problem && <div style={{ marginTop: 12 }}><ErrorNote>{problem}</ErrorNote></div>}
      <Link className="more" href={`/episodes/${ep.id}`}>{editable ? "Robot signals and label editing" : "Robot signals"}</Link>
    </aside>
  );
}
