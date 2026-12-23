"use client";

import { useState } from "react";
import { human, type TrialIn } from "@/lib/api";

const OUTCOMES = ["success", "missed_grasp", "dropped", "missed_target", "other"] as const;

const DRAFT = "schliff-trials";

/** Unsaved trials survive a reload: robot time can't be repeated. Only call this in the browser. */
export function loadDraft(): TrialIn[] {
  try {
    const saved: unknown = JSON.parse(window.localStorage.getItem(DRAFT) ?? "[]");
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}
export function saveDraft(trials: TrialIn[]) {
  try {
    window.localStorage.setItem(DRAFT, JSON.stringify(trials));
  } catch {
    // Private windows may refuse storage. The sheet still works, it just doesn't survive a reload.
  }
}

/** One click per robot trial. Keeps the order, because lighting and motors drift during a session. */
export function TrialSheet({ trials, onChange }: { trials: TrialIn[]; onChange: (t: TrialIn[]) => void }) {
  const [start, setStart] = useState("");
  const won = trials.filter((t) => t.success).length;
  const add = (o: (typeof OUTCOMES)[number]) =>
    onChange([...trials, { start: start.trim(), success: o === "success", failure: o === "success" ? "" : o }]);
  return (
    <fieldset className="trials">
      <legend>Trial {trials.length + 1}</legend>
      <label>Start position<input value={start} onChange={(e) => setStart(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") e.preventDefault(); }} maxLength={40} placeholder="Mark on the table, e.g. 3" /></label>
      <div className="row">
        {OUTCOMES.map((o) => <button key={o} type="button" className="small" onClick={() => add(o)}>{human(o)}</button>)}
      </div>
      {!!trials.length && (
        <>
          <p className="num">{won} of {trials.length} succeeded</p>
          <ol className="trial-list">{trials.map((t, i) => <li key={i} className={t.success ? "lime" : "fail"}>{t.start && `Start ${t.start}: `}{t.success ? "success" : human(t.failure)}</li>)}</ol>
          <button type="button" className="small" onClick={() => onChange(trials.slice(0, -1))}>Undo last trial</button>
        </>
      )}
    </fieldset>
  );
}
