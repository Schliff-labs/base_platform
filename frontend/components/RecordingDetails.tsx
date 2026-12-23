"use client";

import Link from "next/link";
import { useState } from "react";
import { ErrorNote } from "@/components/ui";
import { api, useApi, type Contributor, type Dataset } from "@/lib/api";

/** Who recorded this, how, and what it cost. Goes into the export's manifest and the metrics. */
export function RecordingDetails({ d, onSaved }: { d: Dataset; onSaved: () => void }) {
  const { data: people } = useApi<Contributor[]>("/contributors");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  async function save(f: FormData) {
    setNote("");
    setError("");
    try {
      await api(`/datasets/${d.id}`, "PATCH", {
        contributor_id: Number(f.get("contributor")) || null, protocol_version: f.get("protocol"), hardware: f.get("hardware"),
        cost_eur: f.get("cost") === "" ? null : Number(f.get("cost")), in_metrics: f.get("metrics") === "on",
        customer: f.get("customer"), reuse: f.get("reuse"),
      });
      setNote("Saved");
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <section className="card" style={{ marginTop: 14 }}>
      <h2>Recording details</h2>
      <form key={people ? "ready" : "loading"} onChange={() => setNote("")} onSubmit={(e) => { e.preventDefault(); void save(new FormData(e.currentTarget)); }}>
        <div className="details">
          <label>Contributor
            <select name="contributor" defaultValue={d.contributor_id ?? ""}>
              <option value="">Not set</option>
              {people?.map((c) => <option key={c.id} value={c.id}>{c.code}</option>)}
            </select>
          </label>
          <label>Protocol version<input name="protocol" defaultValue={d.protocol_version} maxLength={40} placeholder="1" /></label>
          <label>Hardware<input name="hardware" defaultValue={d.hardware} maxLength={300} placeholder="SO-101, wrist + top camera" /></label>
          <label>Total cost (EUR)<input name="cost" type="number" min={0} step="0.01" defaultValue={d.cost_eur ?? ""} placeholder="Pay, travel, material" /></label>
          <label>Customer code<input name="customer" defaultValue={d.customer} maxLength={40} pattern="[A-Za-z0-9_\-]*" title="Letters, digits, - and _" placeholder="Empty for our own data" /></label>
          <label>The customer lets us keep
            <select name="reuse" defaultValue={d.reuse}>
              <option value="none">Nothing</option>
              <option value="results">Anonymised results</option>
              <option value="data">Results and data</option>
            </select>
          </label>
        </div>
        <label className="check"><input type="checkbox" name="metrics" defaultChecked={d.in_metrics} />Count in metrics. Turn this off for demos and other people&apos;s data.</label>
        <div className="row"><button disabled={!people}>Save details</button><Link className="muted" href="/contributors">Add a contributor</Link><span className="lime" role="status">{note}</span></div>
        <ErrorNote>{error}</ErrorNote>
      </form>
    </section>
  );
}
