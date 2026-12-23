"use client";

import { useState } from "react";
import { ErrorNote } from "@/components/ui";
import { api, useApi, type SampleRequest } from "@/lib/api";

export default function RequestsPage() {
  const { data, error, reload } = useApi<SampleRequest[]>("/requests", 30000);
  const [problem, setProblem] = useState("");
  return (
    <>
      <div className="head"><div><h1>Requests</h1><p>Sent through the form on the landing page.</p></div></div>
      <ErrorNote>{problem || error}</ErrorNote>
      <section className="card table">
        {data?.length ? (
          <div className="scroll"><table>
            <thead><tr><th>From</th><th>Lab</th><th>Message</th><th>Date</th><th /></tr></thead>
            <tbody>{data.map((r) => (
              <tr key={r.id}>
                <td>{r.name}<br /><a href={`mailto:${encodeURIComponent(r.email)}`}><small>{r.email}</small></a></td>
                <td>{r.lab || "—"}</td>
                <td style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{r.message}</td>
                <td style={{ whiteSpace: "nowrap" }}>{new Date(r.created_at).toLocaleDateString("en-GB")}</td>
                <td><button className="small" onClick={() => api(`/requests/${r.id}`, "DELETE").then(reload, (e: Error) => setProblem(e.message))}>Delete</button></td>
              </tr>
            ))}</tbody>
          </table></div>
        ) : data && <p className="empty">No requests yet.</p>}
      </section>
    </>
  );
}
