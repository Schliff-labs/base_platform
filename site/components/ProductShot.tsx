import { EPISODES } from "@/lib/episodes";

/**
 * The platform's episode view, drawn from our own first recordings (SO-101, "Put the Snickers in the bowl").
 * Verdicts and lengths are what the platform reported for these four episodes.
 */
const ROWS = [
  { id: "ep_000", length: "30.0 s", flags: ["no_grasp", "idle 22.3 s"], note: "gripper never opened" },
  { id: "ep_001", length: "30.0 s", flags: ["not_released"], note: "" },
  { id: "ep_002", length: "30.0 s", flags: [], note: "" },
  { id: "ep_003", length: "29.3 s", flags: [], note: "" },
];
const HELD = ["grasp", "move", "place"];

export function ProductShot() {
  return (
    <figure className="shot">
      <div className="window" aria-label="The Schliff platform showing four checked recordings">
        <div className="window-bar">
          <span className="dots" aria-hidden><i /><i /><i /></span>
          <span className="crumb">Datasets / <b>snickers_in_bowl</b> <em>v1 raw</em></span>
          <span className="pipeline" aria-label="Pipeline steps, all done">
            {["Ingest", "QA video", "QA motion", "Segment", "Review"].map((step) => <span key={step}>{step}</span>)}
          </span>
        </div>
        <div className="table" role="table" aria-label="Episodes">
          <div className="thead" role="row">
            <span role="columnheader">Episode</span><span role="columnheader">Gripper over time</span>
            <span role="columnheader">Flags</span><span role="columnheader">Verdict</span>
          </div>
          {ROWS.map((row, i) => {
            const { grip, steps } = EPISODES[i];
            const line = grip.map((open, j) => `${((j / (grip.length - 1)) * 100).toFixed(2)} ${(30 - open * 26).toFixed(1)}`).join("L");
            const held = steps.filter(([label]) => HELD.includes(label));
            const kept = row.flags.length === 0;
            return (
              <div key={row.id} className={`tr ${kept ? "kept" : "removed"}`} role="row" style={{ animationDelay: `${0.15 + i * 0.12}s` }}>
                <span role="cell"><b>{row.id}</b><small>{row.length}</small></span>
                <span role="cell" className="track">
                  <svg viewBox="0 0 100 32" preserveAspectRatio="none" aria-hidden>
                    {held.length > 0 && <rect x={held[0][1] * 100} width={(held[held.length - 1][2] - held[0][1]) * 100} y="0" height="32" />}
                    <path d={`M${line}`} />
                  </svg>
                  {row.note && <i className="track-note">{row.note}</i>}
                </span>
                <span role="cell" className="flags">{kept ? <em>none</em> : row.flags.map((flag) => <code key={flag}>{flag}</code>)}</span>
                <span role="cell"><span className="verdict">{kept ? "Kept" : "Removed"}</span></span>
              </div>
            );
          })}
        </div>
        <div className="window-foot"><span>2 kept · 2 removed, each with its reason</span><span>1.0 of 2.0 min kept</span></div>
      </div>
      <figcaption>Real output from our SO-101 test bench: four recordings of &ldquo;put the Snickers in the bowl&rdquo;. The line is the gripper opening; <span className="key" /> marks where it holds the object.</figcaption>
    </figure>
  );
}
