"use client";

import { useState } from "react";
import { ErrorNote } from "@/components/ui";
import { api, plural, useApi, type EpisodeRow } from "@/lib/api";

/** Groups neighbouring episodes with the same operator and session: "0–7: A, session 1". */
function groups(episodes: EpisodeRow[]) {
  const out: { first: number; last: number; operator: string; session: string }[] = [];
  for (const { index, operator, session } of episodes) {
    const g = out.at(-1);
    if (g && g.operator === operator && g.session === session) g.last = index;
    else out.push({ first: index, last: index, operator, session });
  }
  return out;
}

export function RecordedBy({ datasetId }: { datasetId: number }) {
  const { data: episodes, reload } = useApi<EpisodeRow[]>(`/datasets/${datasetId}/episodes`);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  async function save(f: FormData) {
    setNote("");
    setError("");
    try {
      const saved = await api<{ episodes: number }>(`/datasets/${datasetId}/recorded`, "POST", {
        first: Number(f.get("first")), last: Number(f.get("last")), operator: f.get("operator"), session: f.get("session"),
      });
      setNote(`Saved for ${plural(saved.episodes, "episode")}`);
      await reload();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  if (!episodes?.length) return null;
  const code = { maxLength: 40, pattern: "[A-Za-z0-9_\\-]*", title: "Letters, digits, - and _" };
  return (
    <section className="card" style={{ marginTop: 14 }}>
      <h2>Who recorded which episodes</h2>
      <p className="muted">Shows later which operator or session produces weak data. Use codes, not names.</p>
      <ul className="plain">{groups(episodes).map((g) => (
        <li key={g.first}><span className="num">{g.first === g.last ? g.first : `${g.first}–${g.last}`}</span>: {g.operator || g.session ? `${g.operator || "operator not set"}, session ${g.session || "not set"}` : "not set"}</li>
      ))}</ul>
      <form onChange={() => setNote("")} onSubmit={(e) => { e.preventDefault(); void save(new FormData(e.currentTarget)); }}>
        <div className="details">
          <label>First episode<input name="first" type="number" min={0} defaultValue={episodes[0].index} required /></label>
          <label>Last episode<input name="last" type="number" min={0} defaultValue={episodes.at(-1)?.index} required /></label>
          <label>Operator<input name="operator" {...code} placeholder="P-01" /></label>
          <label>Session<input name="session" {...code} placeholder="2026-12-28-a" /></label>
        </div>
        <div className="row"><button>Save for these episodes</button><span className="lime" role="status">{note}</span></div>
        <ErrorNote>{error}</ErrorNote>
      </form>
    </section>
  );
}
