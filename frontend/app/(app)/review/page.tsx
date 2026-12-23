"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useMemo, useState } from "react";
import { EpisodeBrowser } from "@/components/EpisodeBrowser";
import { ErrorNote } from "@/components/ui";
import { api, plural, useApi, type DatasetSummary, type EpisodeRow } from "@/lib/api";

function Queue() {
  const dataset = useSearchParams().get("dataset");
  const { data, error, reload } = useApi<EpisodeRow[]>(`/episodes?status=new${dataset ? `&dataset_id=${Number(dataset)}` : ""}`);
  const datasets = useApi<DatasetSummary[]>("/datasets");
  const [problem, setProblem] = useState("");
  // Flagged episodes first, worst score at the top: those need a person most.
  const rows = useMemo(() => data?.toSorted((a, b) => (a.score ?? 2) - (b.score ?? 2)), [data]);
  const raw = datasets.data?.filter((d) => d.kind === "raw" && (d.status.new || d.id === Number(dataset))) ?? [];
  const current = raw.find((d) => d.id === Number(dataset));
  const clean = rows?.filter((e) => e.score !== null && !e.flags.length).length ?? 0;
  const flagged = rows?.filter((e) => e.flags.length).length ?? 0;

  async function applyAll() {
    try {
      await api(`/datasets/${dataset}/apply-suggestions`, "POST");
      setProblem("");
      await Promise.all([reload(), datasets.reload()]);
    } catch (e) {
      setProblem((e as Error).message);
    }
  }

  return (
    <>
      <div className="head">
        <div>
          <h1>Review queue</h1>
          <p>Press K to keep, R to reject, space to play.</p>
        </div>
        {current && clean + flagged > 0 && <button onClick={applyAll}>Keep {clean} clean, reject {flagged} flagged</button>}
      </div>
      <div className="row" style={{ marginBottom: 16 }}>
        <Link className="pill" aria-current={!dataset ? "page" : undefined} href="/review">All datasets</Link>
        {raw.map((d) => <Link key={d.id} className="pill" aria-current={d.id === Number(dataset) ? "page" : undefined} href={`/review?dataset=${d.id}`}>{d.name} · {d.status.new}</Link>)}
      </div>
      <ErrorNote>{problem || error}</ErrorNote>
      {rows && <EpisodeBrowser title={`${plural(rows.length, "episode")} left`} rows={rows} reload={reload} filters={false} advance empty="Nothing left to review." />}
    </>
  );
}

export default function ReviewPage() {
  return <Suspense><Queue /></Suspense>;
}
