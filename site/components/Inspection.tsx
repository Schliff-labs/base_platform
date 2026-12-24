import { EPISODES, type Episode } from "@/lib/episodes";

const HELD = ["grasp", "move", "place"];

/** Four real recordings with the verdict each one got. */
export function Inspection() {
  return (
    <figure className="inspection">
      <ol>{EPISODES.map((episode, i) => <Row key={i} episode={episode} number={i + 1} />)}</ol>
      <figcaption>
        Four recordings from our own robot arm, picking up an object and placing it in a bowl. The line shows how far the gripper is open. <span className="key" /> marks where it holds the object.
      </figcaption>
    </figure>
  );
}

function Row({ episode: { reason, grip, steps }, number }: { episode: Episode; number: number }) {
  const line = grip.map((open, i) => `${((i / (grip.length - 1)) * 100).toFixed(2)} ${(38 - open * 34).toFixed(1)}`).join("L");
  const held = steps.filter(([label]) => HELD.includes(label));
  return (
    <li className={reason ? "removed" : undefined}>
      <b>Recording {number}</b>
      <div className="track">
        <svg viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden>
          {held.length > 0 && <rect x={held[0][1] * 100} width={(held[held.length - 1][2] - held[0][1]) * 100} y="0" height="40" />}
          <path d={`M${line}`} />
        </svg>
        {!reason && (
          <div className="steps">
            {/* Steps too short to fit their name are left blank. */}
            {steps.map(([label, a, b]) => <span key={label} style={{ left: `${a * 100}%`, width: `${(b - a) * 100}%` }}>{b - a > 0.065 && label}</span>)}
          </div>
        )}
      </div>
      <p><strong>{reason ? "Removed" : "Kept"}</strong>{reason ?? "Labelled step by step"}</p>
    </li>
  );
}
