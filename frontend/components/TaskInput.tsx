"use client";

import { api, type EpisodeDetail } from "@/lib/api";

export function TaskInput({ ep, onSaved, onError }: { ep: EpisodeDetail; onSaved: () => void; onError: (message: string) => void }) {
  return (
    <input key={`${ep.id}-${ep.task}`} defaultValue={ep.task} aria-label="Task sentence" placeholder="What does the robot do?" disabled={ep.dataset.kind !== "raw"}
      onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }}
      onBlur={(e) => { if (e.target.value !== ep.task) api(`/episodes/${ep.id}`, "PATCH", { task: e.target.value }).then(onSaved, (x: Error) => onError(x.message)); }} />
  );
}
