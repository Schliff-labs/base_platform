"use client";

import { useState } from "react";
import { ErrorNote } from "@/components/ui";
import { api, pct, useApi, type Contributor } from "@/lib/api";

export default function ContributorsPage() {
  const { data, error, reload } = useApi<Contributor[]>("/contributors");
  const [problem, setProblem] = useState("");

  async function add(el: HTMLFormElement) {
    const f = new FormData(el);
    const number = (key: string) => (f.get(key) === "" ? null : Number(f.get(key)));
    try {
      await api("/contributors", "POST", {
        code: f.get("code"), consent_version: f.get("consent_version"), consent_date: f.get("consent_date") || null,
        hourly_rate_eur: number("rate"), revenue_share_pct: number("share"),
      });
      el.reset();
      setProblem("");
      await reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  }

  return (
    <>
      <div className="head"><div><h1>Contributors</h1><p>The people who record, and what was agreed with them.</p></div></div>
      <ErrorNote>{error}</ErrorNote>
      <div className="split">
        <section className="card table">
          {data?.length ? (
            <div className="scroll"><table>
              <thead><tr><th>Code</th><th>Consent</th><th>Pay</th><th>Revenue share</th><th>Datasets</th><th>Usable</th><th>QA pass rate</th><th /></tr></thead>
              <tbody>{data.map((c) => (
                <tr key={c.id}>
                  <td className="mono">{c.code}</td>
                  <td>{c.consent_version ? `v${c.consent_version.replace(/^v/i, "")}` : "—"}{c.consent_date && <><br /><small>{new Date(c.consent_date).toLocaleDateString("en-GB", { timeZone: "UTC" })}</small></>}</td>
                  <td className="num">{c.hourly_rate_eur === null ? "—" : `€${c.hourly_rate_eur}/h`}</td>
                  <td className="num">{c.revenue_share_pct === null ? "—" : `${c.revenue_share_pct}%`}</td>
                  <td className="num">{c.datasets}</td>
                  <td className="num">{(c.usable_hours * 60).toFixed(0)} min</td>
                  <td className="num">{c.qa_pass ? pct(c.qa_pass.share) : "—"}</td>
                  <td>{!c.datasets && <button className="small" onClick={() => api(`/contributors/${c.id}`, "DELETE").then(reload, (e: Error) => setProblem(e.message))}>Remove</button>}</td>
                </tr>
              ))}</tbody>
            </table></div>
          ) : data && <p className="empty">Nobody added yet. Add yourself first, for example as P-01.</p>}
        </section>
        <section className="card">
          <h2>Add a contributor</h2>
          <form onSubmit={(e) => { e.preventDefault(); void add(e.currentTarget); }}>
            <label>Code<input name="code" required pattern="[A-Za-z0-9_\-]{1,40}" placeholder="P-01" /><small>Not a name: the code is written into exported datasets. Keep the list of names and the signed forms somewhere else.</small></label>
            <label>Consent form version<input name="consent_version" maxLength={40} placeholder="1" /></label>
            <label>Signed on<input name="consent_date" type="date" /></label>
            <label>Hourly pay (EUR)<input name="rate" type="number" min={0} step="0.01" /></label>
            <label>Revenue share (%)<input name="share" type="number" min={0} max={100} step="0.1" /></label>
            <button className="primary">Add</button>
            <ErrorNote>{problem}</ErrorNote>
          </form>
        </section>
      </div>
    </>
  );
}
