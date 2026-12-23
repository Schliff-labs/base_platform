import type { Metadata } from "next";
import Link from "next/link";
import { Mark } from "@/components/Mark";
import { RECEIPT } from "@/lib/receipt";

export const metadata: Metadata = { alternates: { canonical: "/" } };

const DOTS = [
  [42, 82, 3], [154, 62, 2], [113, 98, 2], [226, 92, 2], [190, 133, 2], [72, 144, 2], [128, 184, 3], [205, 205, 3],
  [57, 215, 3], [164, 246, 2], [93, 266, 2], [241, 276, 2], [144, 297, 2], [37, 317, 2], [103, 337, 3], [195, 348, 2],
];
const LINES = [[123, 103], [174, 164], [225, 225], [276, 287]];

const STEPS = [
  ["01 · Capture", "Real hands, real work", "Tradespeople record long, dexterous tasks on the job. Consented, anonymized, audio off."],
  ["02 · Refine", "Quality before volume", "Our pipeline checks every episode, drops the bad ones, segments grasps and labels each step."],
  ["03 · Prove", "Tested on a robot", "We train a policy on raw and refined data and count the successes. You get the receipt."],
];
const REASONS = [
  ["Long-horizon, dexterous", "Multi-step trade tasks, not table-top toys."],
  ["Your schema", "LeRobot today, RLDS and custom formats next."],
  ["Clean rights", "Consent and licensing for every recording."],
  ["Fair to the makers", "The people who record share in the revenue."],
];

function Signal() {
  return (
    <svg className="signal" viewBox="0 0 512 410" role="img" aria-label="Scattered raw points on the left become four clean lines on the right">
      {DOTS.map(([x, y, r]) => <circle key={`${x}-${y}`} cx={x} cy={y} r={r} />)}
      {LINES.map(([from, to], i) => <path key={from} pathLength={1} style={{ animationDelay: `${i * 90}ms` }} d={`M256 ${from}C310 ${from} 340 ${to} 481 ${to}`} />)}
      <text x="32" y="389">raw</text>
      <text x="471" y="389" textAnchor="end">refined</text>
    </svg>
  );
}

export default function Landing() {
  return (
    <>
      <header className="wrap topbar">
        <Link href="/" className="logo"><Mark size={22} /><b>Schliff</b><small>by Nebel Labs</small></Link>
        <nav>
          <a href="#how">How it works</a><a href="#proof">Proof</a><a href="#labs">For labs</a>
          <Link className="button small" href="/signin">Sign in</Link>
        </nav>
      </header>
      <main>
        <section className="wrap hero">
          <div>
            <p className="eyebrow">Manipulation data, refined</p>
            <h1>From fog<br />to signal.</h1>
            <p>Schliff turns raw teleop and egocentric recordings of real tradespeople into training-ready robot data. Every dataset is tested on a robot before it ships.</p>
            <div className="row"><Link className="button primary" href="/request">Request a sample</Link><Link className="button" href="/signin">Sign in</Link></div>
          </div>
          <Signal />
        </section>

        <section className="wrap how" id="how">
          <h2>How it works</h2>
          <ol>{STEPS.map(([step, title, text]) => <li key={step}><span className="mono">{step}</span><h3>{title}</h3><p>{text}</p></li>)}</ol>
        </section>

        <section className="wrap proof" id="proof">
          <div>
            <div>
              <p className="eyebrow">Every dataset ships with an eval card</p>
              <h2>Same task. Same robot. More successes.</h2>
            </div>
            <div>
              <dl>
                <div><dt>Raw data</dt><dd>{RECEIPT ? `${RECEIPT.raw} / ${RECEIPT.trials}` : "pending"}</dd></div>
                <div><dt>Refined by Schliff</dt><dd>{RECEIPT ? `${RECEIPT.refined} / ${RECEIPT.trials}` : "pending"}</dd></div>
              </dl>
              <p>{RECEIPT ? `${RECEIPT.policy}, ${RECEIPT.trials} trials each. Task: ${RECEIPT.task}.` : "Policy, trials and task listed on every card. Our first results will appear here."}</p>
            </div>
          </div>
        </section>

        <section className="wrap labs" id="labs">
          <div>
            <h2>For robotics labs</h2>
            <p>Tell us where your model fails. We bring the data for that task, in the format you train on.</p>
            <Link className="button primary" href="/request">Request a sample</Link>
          </div>
          <ul>{REASONS.map(([title, text]) => <li key={title}><b>{title}</b><p>{text}</p></li>)}</ul>
        </section>
      </main>
      <footer className="foot"><div className="wrap"><span>© 2026 Nebel Labs · Munich</span><span>From fog to signal.</span></div></footer>
    </>
  );
}
