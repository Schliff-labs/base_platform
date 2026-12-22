"use client";

import { useCallback, useState } from "react";
import { Inspector } from "@/components/Inspector";
import { Flag, Score, StatusText } from "@/components/ui";
import { episodeName, type EpisodeRow } from "@/lib/api";

const FILTERS = {
  All: () => true,
  Kept: (e: EpisodeRow) => e.status === "kept",
  Flagged: (e: EpisodeRow) => e.flags.length > 0,
};
type Filter = keyof typeof FILTERS;

/** Episode table with the inspector beside it. `advance` moves on after each decision. */
export function EpisodeBrowser({ title = "Episodes", rows, reload, filters = true, advance = false, empty }: {
  title?: string; rows: EpisodeRow[]; reload: () => Promise<unknown>; filters?: boolean; advance?: boolean; empty: string;
}) {
  const [filter, setFilter] = useState<Filter>("All");
  const [picked, setPicked] = useState<number | null>(null);
  const shown = rows.filter(FILTERS[filter]);
  const selected = shown.find((e) => e.id === picked) ?? shown[0];
  const showDataset = rows.some((e) => e.dataset);

  const onDecided = useCallback(async (id: number) => {
    if (advance) {
      const at = shown.findIndex((e) => e.id === id);
      setPicked((shown[at + 1] ?? shown[at - 1])?.id ?? null);
    }
    await reload();
  }, [advance, shown, reload]);

  return (
    <div className="split">
      <section className="card table">
        <header>
          <h2>{title}</h2>
          {filters && (
            <div className="tabs">
              {(Object.keys(FILTERS) as Filter[]).map((f) => <button key={f} aria-pressed={f === filter} onClick={() => setFilter(f)}>{f}</button>)}
            </div>
          )}
        </header>
        {shown.length ? (
          <div className="scroll">
            <table>
              <thead><tr><th>Episode</th>{showDataset && <th>Dataset</th>}<th>Source</th><th>Length</th><th>QA score</th><th>Flags</th><th>Status</th></tr></thead>
              <tbody>
                {shown.map((e) => (
                  <tr key={e.id} className="link" aria-selected={e.id === selected?.id} tabIndex={0} onClick={() => setPicked(e.id)}
                    onKeyDown={(k) => { if (k.key === "Enter") setPicked(e.id); }}>
                    <td className="mono">{episodeName(e)}</td>
                    {showDataset && <td>{e.dataset?.name}</td>}
                    <td>{e.source === "teleop" ? "Teleop" : "Egocentric"}</td>
                    <td className="num" style={{ whiteSpace: "nowrap" }}>{e.duration_s.toFixed(1)} s</td>
                    <td><Score e={e} /></td>
                    <td><div className="row" style={{ gap: 4 }}>{e.flags.length ? e.flags.map((f) => <Flag key={f} name={f} text={e.flag_text[f]} />) : "—"}</div></td>
                    <td><StatusText status={e.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <p className="empty">{rows.length ? "No episodes match this filter." : empty}</p>}
      </section>
      {selected && <Inspector key={selected.id} id={selected.id} onDecided={onDecided} />}
    </div>
  );
}
