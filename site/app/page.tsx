import type { Metadata } from "next";
import Link from "next/link";
import { Footer } from "@/components/Footer";
import { Logo } from "@/components/Logo";
import { ProductShot } from "@/components/ProductShot";
import { EPISODES } from "@/lib/episodes";
import { NOTES } from "@/lib/notes";
import { RECEIPT } from "@/lib/receipt";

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
const POLICIES = [
  ["raw", "Raw data", "Every recording, as it came in"],
  ["refined", "Refined by Schliff", "Flagged episodes removed after review"],
  ["random", "Random removal", "The same number removed at random. The control."],
] as const;
const PROTOCOL: [string, string][] = [
  ["Robot", "SO-101 arm, one task, the same setup for every run"],
  ["Policy", "ACT, trained three times with the same settings"],
  ["Trials", "At least 50 per policy, from five marked start positions"],
  ["Control", "Random removal shows whether any cut would have helped"],
  ["Publication", "The result goes on this page, whatever it shows"],
];
const PRINCIPLES: [string, string, string][] = [
  ["no-stake", "We own no data", "None of the datasets we check are ours, so we gain nothing from a kind verdict."],
  ["reasons", "Every removal has a reason", "Nothing is dropped as a score. Each episode we cut is listed with what went wrong."],
  ["human", "A person decides", "The checks flag. A person reviews every flagged episode before it is removed."],
  ["control", "A control in every test", "Each robot test includes random removal, so a result can't come from cutting alone."],
];

export default function Landing() {
  const steps = EPISODES[2].steps;
  return (
    <>
      <header className="topbar"><div className="wrap">
        <Logo />
        <nav>
          <a href="#product">Product</a><a href="#bench">Benchmark</a><a href="#neutral">Why neutral</a><a href="#notes">Lab notes</a>
          {PLATFORM && <a href={`${PLATFORM}/signin`}>Sign in</a>}
        </nav>
        <Link className="button primary small" href="/request">Request a data check</Link>
      </div></header>

      <main>
        <section className="hero">
          <div className="wrap">
            <a className="announce" href="#notes"><span>Lab note</span>First recordings checked on our SO-101 bench <i aria-hidden>→</i></a>
            <h1>The independent <span className="hl">test lab</span> for robot training data.</h1>
            <div className="hero-foot">
              <p className="lede">Schliff checks every demonstration before you train on it, tells you what to keep and why, and proves the result on a real robot. We don&apos;t sell data, so our verdict takes no side.</p>
              <div className="row"><Link className="button primary" href="/request">Request a data check</Link><a className="button ghost" href="#bench">See the benchmark</a></div>
            </div>
            <ProductShot />
          </div>
        </section>

        <section className="wrap stack" aria-label="Works with">
          <p>Works with the stack you already train on</p>
          <ul>{STACK.map((item) => <li key={item}>{item}</li>)}</ul>
        </section>

        <section className="wrap product" id="product">
          <header className="section-head">
            <span className="eyebrow">The lab</span>
            <h2>More hours don&apos;t make better data. <span className="dim">Better episodes do.</span></h2>
          </header>
          <div className="products">
            <article>
              <span className="tag">01 · Check</span>
              <h3>A verdict on every episode</h3>
              <p>Motion, gripper, timing and video are measured in every recording, and each problem gets a name.</p>
              <div className="mini mini-check" aria-hidden>
                <div><b>ep_000</b><code>no_grasp</code><span>Removed</span></div>
                <div><b>ep_001</b><code>not_released</code><span>Removed</span></div>
                <div className="ok"><b>ep_002</b><em>clean</em><span>Kept</span></div>
              </div>
            </article>
            <article>
              <span className="tag">02 · Refine</span>
              <h3>A dataset you can train on</h3>
              <p>A person reviews what was flagged. Pick-and-place episodes are labelled from reach to release, and you get a versioned LeRobot dataset back.</p>
              <div className="mini mini-steps" aria-label="Step labels of one recording">
                <div className="bar">{steps.map(([label, a, b]) => <span key={label} className={["grasp", "move", "place"].includes(label) ? "held" : undefined} style={{ flexGrow: Math.max(b - a, 0.04) }} />)}</div>
                <ul>{steps.map(([label]) => <li key={label} className={["grasp", "move", "place"].includes(label) ? "held" : undefined}>{label}</li>)}</ul>
              </div>
            </article>
            <article>
              <span className="tag">03 · Prove</span>
              <h3>A result from a real robot</h3>
              <p>The same policy learns from raw, refined and randomly cut data. A robot counts the successes.</p>
              <div className="mini mini-prove" aria-hidden>
                {POLICIES.map(([key, name]) => <div key={key} className={key}><span>{name}</span><i /><em>{RECEIPT ? `${RECEIPT[key]}/${RECEIPT.trials}` : "—"}</em></div>)}
              </div>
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

        <section className="wrap bench" id="bench">
          <header className="section-head">
            <span className="eyebrow">Schliff Bench 01</span>
            <h2>Does refined data beat raw? <span className="dim">We test it on a robot.</span></h2>
            <p>One task, one policy, three training sets. The third is the control: it shows whether our checks picked the right episodes, or whether any cut would have helped.</p>
          </header>
          <div className="bench-grid">
            <div className="board">
              <div className="board-head">
                <span>Training data</span><span>Success</span>
                <span className={`status${RECEIPT ? " done" : ""}`}>{RECEIPT ? `${RECEIPT.policy} · ${RECEIPT.task}` : "Protocol fixed · trials not run yet"}</span>
              </div>
              {POLICIES.map(([key, name, text], i) => (
                <div key={key} className={`board-row ${key}`}>
                  <span className="rank">{i + 1}</span>
                  <span><b>{name}</b><small>{text}</small></span>
                  <span className="score">
                    <i className={RECEIPT ? undefined : "empty"}><span style={{ width: RECEIPT ? `${(RECEIPT[key] / RECEIPT.trials) * 100}%` : "0%" }} /></i>
                    <em>{RECEIPT ? `${RECEIPT[key]} / ${RECEIPT.trials}` : "pending"}</em>
                  </span>
                </div>
              ))}
            </div>
            <dl className="protocol">
              {PROTOCOL.map(([term, text]) => <div key={term}><dt>{term}</dt><dd>{text}</dd></div>)}
            </dl>
          </div>
        </section>

        <section className="wrap neutral" id="neutral">
          <header className="section-head">
            <span className="eyebrow">Why neutral</span>
            <h2>We don&apos;t sell data. <span className="dim">We judge it.</span></h2>
            <p>A seller who checks their own data has a reason to like the answer. Our verdict reads the same to the team that recorded the data and the team that buys it.</p>
          </header>
          <ul className="principles">
            {PRINCIPLES.map(([key, title, text]) => <li key={key}><span className="seal" aria-hidden /><h3>{title}</h3><p>{text}</p></li>)}
          </ul>
          <div className="offers">
            <article>
              <span className="eyebrow">For robotics teams</span>
              <h3>Know before you train.</h3>
              <p>Send one to two hours of raw demonstrations. You get a verdict on every episode and a curated dataset. Where we can reproduce the task on our arm, we can test it on the robot too.</p>
              <Link className="button primary" href="/request">Request a data check</Link>
            </article>
            <article>
              <span className="eyebrow">For data sellers</span>
              <h3>Ship with proof.</h3>
              <p>We are developing an independent check for delivered batches, so your buyers can see what was tested before they spend a training run on it. Help us shape it.</p>
              <Link className="button ghost" href="/request?for=seller">Talk to us</Link>
            </article>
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
            <h2>Send us one hour of raw data.</h2>
            <p>In LeRobot v2.1 or v3.0. The first checks are free while we work with our first partners.</p>
            <Link className="button primary" href="/request">Request a data check</Link>
          </div>
        </section>
      </main>
      <Footer />
    </>
  );
}
