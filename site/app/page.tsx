import type { Metadata } from "next";
import Link from "next/link";
import { Footer } from "@/components/Footer";
import { Logo } from "@/components/Logo";
import { ProductShot } from "@/components/ProductShot";
import { NOTES } from "@/lib/notes";

// Set this once the platform is online behind sign-in. Until then there is nothing to sign in to.
const PLATFORM = process.env.NEXT_PUBLIC_PLATFORM_URL;

export const metadata: Metadata = { alternates: { canonical: "/" } };

// What the platform reads and runs today. Not customers.
const STACK = ["LeRobot v2.1", "LeRobot v3.0", "SO-100", "SO-101", "ACT"];
const FLAGS: [string, string][] = [
  ["idle", "long stretches without motion"],
  ["no_grasp", "the gripper never tried"],
  ["failed_grasp", "closed on nothing"],
  ["not_released", "object never put down"],
  ["regrasp", "picked up more than once"],
  ["jerky", "shaky or jumping commands"],
  ["blurry", "frames too soft to learn from"],
];
// The gaps in robot data that each pilot dataset is built around.
const GAPS: [string, string, string][] = [
  ["Failures and recoveries", "Demonstrations rarely show a slip, a part that binds or a second try.",
    "Skilled workers recover all day. We keep those moments, and the worker explains what went wrong and how they fixed it."],
  ["Long, multi-step tasks", "Most datasets are short pick-and-place clips.",
    "Trade work runs for minutes. Every recording is labelled by task, subtask and step, with timestamps."],
  ["Hands in 3D", "Video alone flattens the hands into two dimensions.",
    "Each frame comes with estimated 3D hand poses and a confidence score, so you know which frames to trust."],
  ["Success, defined by experts", "\u201cDid it work?\u201d is hard to check for real tasks.",
    "The worker who did the task writes down what done looks like, as checks you can use to evaluate a policy."],
];
const MEASURES: [string, string][] = [
  ["Usable share", "Recorded time that passes every check"],
  ["Hands visible", "Share of frames with both hands found"],
  ["Label accuracy", "Step labels checked by hand on a random sample"],
  ["Recoveries", "Failure-and-recovery segments per hour"],
];

export default function Landing() {
  return (
    <>
      <header className="topbar"><div className="wrap">
        <Logo />
        <nav>
          <a href="#offers">What we do</a><a href="#gaps">Expert data</a><a href="#quality">Quality</a><a href="#notes">Lab notes</a>
          {PLATFORM && <a href={`${PLATFORM}/signin`}>Sign in</a>}
        </nav>
        <Link className="button primary small" href="/request?for=data">Tell us what to record</Link>
      </div></header>

      <main>
        <section className="hero">
          <div className="wrap">
            <Link className="announce" href="/request?for=data"><span>Pilot</span>Tell us which tasks our first expert datasets should cover <i aria-hidden>→</i></Link>
            <h1>Expert demonstrations, <span className="hl">refined</span> for robot learning.</h1>
            <div className="hero-foot">
              <p className="lede">We record how skilled workers do real tasks, and we clean and label the robot data you already have. Every episode is checked, every step is labelled, and every removal comes with its reason.</p>
              <div className="row"><Link className="button primary" href="/request?for=data">Tell us what to record</Link><Link className="button ghost" href="/request">Check my recordings</Link></div>
            </div>
            <ProductShot />
          </div>
        </section>

        <section className="wrap stack" aria-label="Works with">
          <p>Works with the stack you already train on</p>
          <ul>{STACK.map((item) => <li key={item}>{item}</li>)}</ul>
        </section>

        <section className="wrap product" id="offers">
          <header className="section-head">
            <span className="eyebrow">What we do</span>
            <h2>Two ways to better data. <span className="dim">One pipeline behind both.</span></h2>
          </header>
          <div className="offers big">
            <article>
              <div className="offer-top"><span className="eyebrow">For robotics and manufacturing AI</span><span className="status">Pilot datasets in progress</span></div>
              <h3>Expert data</h3>
              <p>Skilled workers doing real tasks in workshops and factories, recorded from their point of view. Small, careful datasets that capture how an expert works and why, made to the tasks and sensors you need.</p>
              <ul className="ticks">
                <li>Failures and recoveries kept and labelled</li>
                <li>Task, subtask and step labels with timestamps</li>
                <li>The expert explains each decision and correction</li>
                <li>3D hand poses and expert-written success criteria</li>
              </ul>
              <Link className="button primary" href="/request?for=data">Tell us what to record</Link>
            </article>
            <article>
              <div className="offer-top"><span className="eyebrow">For robotics teams</span><span className="status done">Available now</span></div>
              <h3>Data check</h3>
              <p>Send us your own teleoperation recordings. You get a verdict on every episode, step labels, and a cleaned dataset back in LeRobot format.</p>
              <ul className="ticks">
                <li>Motion, gripper, timing and video measured</li>
                <li>Each problem named, each removal explained</li>
                <li>A person reviews every flagged episode</li>
                <li>A versioned dataset, ready to train</li>
              </ul>
              <Link className="button ghost" href="/request">Check my recordings</Link>
            </article>
          </div>
          <div className="catch">
            <div>
              <h3>What we catch</h3>
              <p>The problems a policy learns from without anyone noticing, until a training run doesn&apos;t work.</p>
            </div>
            <ul>{FLAGS.map(([flag, text]) => <li key={flag}><code>{flag}</code><span>{text}</span></li>)}</ul>
          </div>
        </section>

        <section className="wrap gaps" id="gaps">
          <header className="section-head">
            <span className="eyebrow">Expert data</span>
            <h2>Built around what robot data is missing.</h2>
            <p>More hours of the same short clips don&apos;t teach a robot to recover, to finish a long task, or why an expert does what they do. Each pilot dataset is built around four gaps.</p>
          </header>
          <ul className="principles">
            {GAPS.map(([title, gap, answer]) => <li key={title}><span className="seal" aria-hidden /><h3>{title}</h3><p className="gap">{gap}</p><p>{answer}</p></li>)}
          </ul>
        </section>

        <section className="wrap bench" id="quality">
          <header className="section-head">
            <span className="eyebrow">Quality</span>
            <h2>Measured, not promised.</h2>
            <p>Every dataset ships with its own numbers, measured by the same checks shown above. If a number is weak, you see it before you pay.</p>
          </header>
          <div className="bench-grid">
            <div className="board">
              <div className="board-head"><span>Measured for every dataset</span><span /><span className="status">First pilot dataset in progress</span></div>
              {MEASURES.map(([name, text], i) => (
                <div key={name} className="board-row">
                  <span className="rank">{i + 1}</span>
                  <span><b>{name}</b><small>{text}</small></span>
                  <span className="score"><i className="empty" /><em>pending</em></span>
                </div>
              ))}
            </div>
            <dl className="protocol">
              <div><dt>Consent</dt><dd>Everyone we record signs a consent form and is paid for their time</dd></div>
              <div><dt>Privacy</dt><dd>No faces, no sound in the video, no locations. Device details are removed at upload</dd></div>
              <div><dt>Partners</dt><dd>Workshops and factories decide which of their tasks may be shared. Their own processes stay theirs</dd></div>
              <div><dt>Format</dt><dd>Video with labels, commentary and hand poses, or LeRobot for robot recordings</dd></div>
              <div><dt>Your recordings</dt><dd>Data you send us for a check is never sold, shared or used for training without your written permission</dd></div>
            </dl>
          </div>
        </section>

        <section className="wrap notes" id="notes">
          <header className="section-head">
            <span className="eyebrow">Lab notes</span>
            <h2>What we built and tested, <span className="dim">as it happens.</span></h2>
          </header>
          <ol>{NOTES.map(([date, text]) => <li key={text}><time>{date}</time><p>{text}</p></li>)}</ol>
        </section>

        <section className="closing">
          <div className="wrap">
            <h2>Which task can&apos;t your robot learn yet?</h2>
            <p>Tell us, and we&apos;ll tell you what it takes to record it well. Or send an hour of your own recordings: the first checks are free.</p>
            <div className="row center"><Link className="button primary" href="/request?for=data">Tell us what to record</Link><Link className="button ghost" href="/request">Check my recordings</Link></div>
          </div>
        </section>
      </main>
      <Footer />
    </>
  );
}
