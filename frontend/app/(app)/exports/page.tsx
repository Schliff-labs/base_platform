"use client";

import Link from "next/link";
import { ErrorNote } from "@/components/ui";
import { minutes, useApi, type DatasetSummary } from "@/lib/api";

export default function ExportsPage() {
  const { data, error } = useApi<DatasetSummary[]>("/datasets");
  const exports = data?.filter((d) => d.kind === "curated").sort((a, b) => b.id - a.id) ?? [];
  const parent = (d: DatasetSummary) => data?.find((p) => p.id === d.parent_id);
  return (
    <>
      <div className="head"><div><h1>Exports</h1><p>Curated datasets: LeRobot v3 for robot recordings, video with labels and a dataset card for first-person recordings.</p></div></div>
      <ErrorNote>{error}</ErrorNote>
      <section className="card table">
        {exports.length ? (
          <div className="scroll"><table>
            <thead><tr><th>Dataset</th><th>Episodes</th><th>Length</th><th>Exported</th><th>Folder</th><th /></tr></thead>
            <tbody>{exports.map((d) => (
              <tr key={d.id}>
                <td><Link className="mono" href={`/datasets/${d.id}`}>{d.name}</Link> v{d.version}</td>
                <td className="num" style={{ whiteSpace: "nowrap" }}>{d.episodes} of {parent(d)?.episodes}</td>
                <td className="num" style={{ whiteSpace: "nowrap" }}>{minutes(d.duration_s)}</td>
                <td style={{ whiteSpace: "nowrap" }}>{new Date(d.created_at).toLocaleDateString("en-GB")}</td>
                <td><code>{d.root}</code></td>
                <td>{d.source === "teleop" && <Link className="button small" href={`/training?dataset=${d.id}`}>Train</Link>}</td>
              </tr>
            ))}</tbody>
          </table></div>
        ) : data && <p className="empty">No exports yet. Review a dataset, then choose Export.</p>}
      </section>
    </>
  );
}
