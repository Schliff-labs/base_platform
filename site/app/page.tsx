import type { Metadata } from "next";
import Link from "next/link";
import { Footer } from "@/components/Footer";
import { Mark } from "@/components/Mark";
import { RECEIPT } from "@/lib/receipt";

// Set this once the platform is online behind sign-in. Until then there is nothing to sign in to.
const PLATFORM = process.env.NEXT_PUBLIC_PLATFORM_URL;

export const metadata: Metadata = { alternates: { canonical: "/" } };

const STEPS = [
  ["01", "Intake", "Raw teleoperation recordings come in as they are, with the consent of the people who made them on record."],
  ["02", "Inspect", "Every episode is measured for blur, lighting, idle time, jerky motion and failed grasps."],
  ["03", "Separate", "Episodes that fall short are flagged. A person reviews them and decides what stays."],
  ["04", "Finish", "Each step is labelled, from reach to release. The result is a versioned dataset that lists what was removed and why."],
];
const REASONS = [
  ["Ready to train on", "Delivered in LeRobot format. RLDS and custom formats are planned."],
  ["Traceable", "Every dataset version points back to the raw recordings it came from."],
  ["Clear rights", "No recording is exported until consent is confirmed."],
  ["Skilled work", "We are building toward long, multi-step tasks recorded by tradespeople, who we want to share in the revenue."],
];

const W = 512, START = 32, END = 480;

/** One recording as a line: rough where it comes in, smooth once refined. */
function trace(row: number): string {
  const y = 92 + row * 64;
  const points = [];
  for (let x = START; x <= END; x += 4) {
    const t = (x - START) / (END - START);
    const rough = 21 * Math.max(0, 1 - t / 0.72) ** 1.3;
    const noise = Math.sin(x * 0.61 + row * 2.1) * 0.5 + Math.sin(x * 1.37 + row * 4.7) * 0.35 + Math.sin(x * 0.23 + row) * 0.3;
    const shape = Math.sin(t * Math.PI * 1.4 + row * 0.9) * 9;
    points.push(`${x} ${(y + shape + noise * rough).toFixed(1)}`);
  }
  return `M${points.join("L")}`;
}

function Refining() {
  return (
    <svg className="refining" viewBox={`0 0 ${W} 380`} role="img" aria-label="Four rough lines on the left become smooth from left to right">
      <defs>
        <linearGradient id="finish" gradientUnits="userSpaceOnUse" x1={START} x2={END}>
          <stop offset="0.1" stopColor="#6b6e77" /><stop offset="0.75" stopColor="#c7f35e" />
        </linearGradient>
      </defs>
      {[181, 331].map((x) => <line key={x} x1={x} x2={x} y1="48" y2="318" />)}
      {[0, 1, 2, 3].map((row) => <path key={row} d={trace(row)} />)}
      <text x={START} y="352">raw</text>
      <text x={W / 2} y="352" textAnchor="middle">inspect + separate</text>
      <text x={END} y="352" textAnchor="end">refined</text>
    </svg>
  );
}

export default function Landing() {
  return (
    <>
      <header className="wrap topbar">
        <Link href="/" className="logo"><Mark size={22} /><b>Schliff Labs</b></Link>
        <nav>
          <a href="#process">Process</a><a href="#results">Results</a><a href="#labs">For labs</a>
          {PLATFORM && <a className="button small" href={`${PLATFORM}/signin`}>Sign in</a>}
        </nav>
      </header>
      <main>
        <section className="wrap hero">
          <div>
            <h1>The refinery for robot training data.</h1>
            <p>Schliff Labs takes in raw robot recordings, inspects every episode, separates out the poor ones and labels the rest. What comes out is ready to train on.</p>
            <div className="row"><Link className="button primary" href="/request">Request a sample</Link><a className="button" href="#process">See the process</a></div>
          </div>
          <Refining />
        </section>

        <section className="wrap how" id="process">
          <h2>From raw recording to finished dataset</h2>
          <p className="lead">Crude oil is not fuel until it has been refined. Raw recordings are no different: they contain pauses, blurred frames and failed attempts that a model would learn from too.</p>
          <ol>{STEPS.map(([n, title, text]) => <li key={n}><span className="mono">{n}</span><h3>{title}</h3><p>{text}</p></li>)}</ol>
          <p className="name"><b>Feinschliff</b> is German for the final, precise finishing pass on a workpiece. It is where our name comes from.</p>
        </section>

        <section className="wrap proof" id="results">
          <div>
            <div>
              <h2>Measured on a real robot</h2>
              <p>{RECEIPT ? "One policy trained on raw data, one on refined data. Same task, same robot, same number of trials." : "We are preparing our first test: one policy trained on raw data, one on refined data. Same task, same robot, same number of trials."}</p>
            </div>
            <div>
              <dl>
                <div><dt>Raw data</dt><dd>{RECEIPT ? `${RECEIPT.raw} / ${RECEIPT.trials}` : "pending"}</dd></div>
                <div><dt>Refined data</dt><dd>{RECEIPT ? `${RECEIPT.refined} / ${RECEIPT.trials}` : "pending"}</dd></div>
              </dl>
              <p>{RECEIPT ? `Successful trials. ${RECEIPT.policy}, task: ${RECEIPT.task}.` : "We will publish the result here, whatever it shows."}</p>
            </div>
          </div>
        </section>

        <section className="wrap labs" id="labs">
          <div>
            <h2>For robotics labs</h2>
            <p>Tell us which task your model struggles with and which format you train on. We will tell you what we can offer.</p>
            <Link className="button primary" href="/request">Request a sample</Link>
          </div>
          <ul>{REASONS.map(([title, text]) => <li key={title}><b>{title}</b><p>{text}</p></li>)}</ul>
        </section>
      </main>
      <Footer />
    </>
  );
}
