"use client";

import { EpisodeBrowser } from "@/components/EpisodeBrowser";
import { ErrorNote } from "@/components/ui";
import { useApi, type EpisodeRow } from "@/lib/api";

export default function EpisodesPage() {
  const { data, error, reload } = useApi<EpisodeRow[]>("/episodes");
  return (
    <>
      <div className="head"><div><h1>Episodes</h1><p>Every raw recording, across all datasets.</p></div></div>
      <ErrorNote>{error}</ErrorNote>
      {data && <EpisodeBrowser title={`${data.length} episodes`} rows={data} reload={reload} empty="No recordings yet. Add a dataset to start." />}
    </>
  );
}
