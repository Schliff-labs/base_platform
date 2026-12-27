import Link from "next/link";
import { useState } from "react";
import { PushMap } from "@/components/PushMap";
import { Meter } from "@/components/ui";
import { human, plural, useApi, type Job, type PushData } from "@/lib/api";

const colour = (i: number) => `var(--series-${(i % 6) + 1})`;

/** Phone videos of a push: find where object and hand were, look at it, then train on it. */
export function Pushes({ datasetId, job, onTrack }: { datasetId: number; job: Job | null; onTrack: () => void }) {
  const running = job?.kind === "pushes";
  // Asks again once tracking has finished.
  const { data } = useApi<PushData | null>(`/datasets/${datasetId}/pushes${running ? "?running" : ""}`);
  const [open, setOpen] = useState<number | null>(null);
  const shown = data?.tracks.find((t) => t.episode === open);
  return (
    <section className="card" style={{ marginBottom: 22 }}>
      <div className="head" style={{ marginBottom: 12 }}>
        <div>
          <h2>Learn a push</h2>
          <p>For videos of a hand pushing a white round object onto a yellow note between four playing cards, filmed from above.</p>
        </div>
        <div className="row">
          <button className={data ? "" : "primary"} disabled={!!job} onClick={onTrack}>{data ? "Find the paths again" : "Find the paths"}</button>
          {data && <Link className="button primary" href={`/training?dataset=${datasetId}`}>Train on {plural(data.tracks.length, "video")}</Link>}
        </div>
      </div>
      {running && <Meter tone="lime" value={job.total ? job.progress / job.total : 0} label={human(job.message || "Waiting")} />}
      {running && <p className="muted" style={{ marginTop: 8 }}>{job.message || "Waiting"}. This can take a few minutes.</p>}
      {data && (
        <div className="pushes">
          <PushMap label="Paths of the object in every video" cards={data.cards} note={data.tracks[0].note}
            paths={data.tracks.map((t, i) => ({ name: `Video ${t.episode}`, points: t.object.filter((_, k) => k % 4 === 0), color: colour(i), dot: String(t.episode) }))} />
          <div className="stack">
            <div className="scroll"><table>
              <thead><tr><th>Video</th><th>Start</th><th>End</th><th>Object seen</th><th>Hand seen while pushing</th><th /></tr></thead>
              <tbody>
                {data.tracks.map((t, i) => (
                  <tr key={t.episode} aria-selected={open === t.episode}>
                    <td className="num"><i className="dot" style={{ background: colour(i) }} />{t.episode}</td>
                    <td className="num">{t.start_cm.toFixed(1)} cm</td>
                    <td className={`num ${t.end_cm < 3 ? "" : "fail"}`}>{t.end_cm.toFixed(1)} cm</td>
                    <td className={`num ${t.object_found > 0.9 ? "" : "fail"}`}>{Math.round(t.object_found * 100)}%</td>
                    <td className={`num ${t.push_found > 0.8 ? "" : "fail"}`}>{Math.round(t.push_found * 100)}%</td>
                    <td><button className="small" onClick={() => setOpen(open === t.episode ? null : t.episode)}>{open === t.episode ? "Close" : "Watch"}</button></td>
                  </tr>
                ))}
              </tbody>
            </table></div>
            {shown && <video key={shown.episode} src={`/api/datasets/${datasetId}/pushes/${shown.episode}/video`} controls autoPlay muted loop playsInline style={{ maxHeight: 520, maxWidth: "100%", borderRadius: 12, justifySelf: "center" }} />}
            <small>Watch every video once. Blue has to stay on the object, and the pink dot has to be where the hand touches it. Reject a video below if it doesn&apos;t fit: rejected videos are not used for training.</small>
          </div>
        </div>
      )}
    </section>
  );
}
