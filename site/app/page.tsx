import type { Metadata } from "next";
import Link from "next/link";
import { Footer } from "@/components/Footer";
import { Logo } from "@/components/Logo";
import { ProductShot } from "@/components/ProductShot";
import { EPISODES } from "@/lib/episodes";
import { RECEIPT } from "@/lib/receipt";

// Set this once the platform is online behind sign-in. Until then there is nothing to sign in to.
const PLATFORM = process.env.NEXT_PUBLIC_PLATFORM_URL;

export const metadata: Metadata = { alternates: { canonical: "/" } };

// Only what the platform does today.
const FACTS = ["LeRobot v2.1 and v3.0", "SO-100 / SO-101 arms", "ACT policies", "Human review on every removal"];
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
  ["random", "Random removal", "The same number of episodes, removed at random"],
] as const;
const HOW = [
  ["Send", "A LeRobot folder or an upload. One to two hours of demonstrations is enough for a first check."],
  ["Refine", "Every episode is measured and labelled. A person reviews whatever was flagged and decides."],
  ["Prove", "The same policy learns from raw, refined and randomly cut data. A real robot counts the successes."],
];

export default function Landing() {
  const labelled = EPISODES[2].steps;
  return (
    <>
      <header className="topbar"><div className="wrap">
        <Logo />
        <nav>
          <a href="#product">Product</a><a href="#receipt">Receipt</a><a href="#neutral">Why neutral</a>
          {PLATFORM && <a href={`${PLATFORM}/signin`}>Sign in</a>}
        </nav>
        <Link className="button primary small" href="/request">Request a data check</Link>
      </div></header>

      <main>
        <section className="hero">
          <div className="wrap">
            <span className="pill"><i aria-hidden /> Running on an SO-101 test bench</span>
            <h1>Know which robot data makes your robot <span className="hl">better</span>.</h1>
            <p className="lede">Schliff checks every demonstration before you train on it: what to keep, what to drop, and why. Then it proves the result on a real robot. Independent, because we don&apos;t sell data.</p>
            <div className="row center"><Link className="button primary" href="/request">Request a data check</Link><a className="button ghost" href="#product">See the product</a></div>
            <ProductShot />
            <ul className="facts">{FACTS.map((fact) => <li key={fact}>{fact}</li>)}</ul>
          </div>
        </section>

        <section className="wrap product" id="product">
          <header className="section-head">
            <span className="eyebrow">Product</span>
            <h2>More hours don&apos;t make better data. <span className="dim">Better episodes do.</span></h2>
          </header>
          <div className="bento">
            <article className="span2">
              <h3>Every episode gets a verdict</h3>
              <p>We read LeRobot v2.1 and v3.0. Motion, gripper, timing and video are measured in every episode, and each problem gets a name, so you see what went wrong, not just a score.</p>
              <ul className="flaglist">{FLAGS.map(([flag, text]) => <li key={flag}><code>{flag}</code><span>{text}</span></li>)}</ul>
            </article>
            <article>
              <h3>A person decides</h3>
              <p>Nothing is dropped silently. Flagged episodes go to review, and every removal keeps its reason.</p>
              <div className="review" aria-hidden>
                <div><b>ep_001</b><code>not_released</code></div>
                <div className="choices"><span>Keep</span><span className="on">Reject</span></div>
              </div>
            </article>
            <article>
              <h3>Steps, labelled for you</h3>
              <p>Pick-and-place episodes are cut from reach to release.</p>
              <div className="segments" aria-label="Step labels of one recording">
                {labelled.map(([label, a, b]) => <span key={label} className={["grasp", "move", "place"].includes(label) ? "held" : undefined} style={{ flexGrow: Math.max(b - a, 0.14) }}>{label}</span>)}
              </div>
            </article>
            <article className="span2">
              <h3>Back in the format you train on</h3>
              <p>You get a versioned LeRobot dataset that lists what was removed and why. Train on it the way you already do.</p>
              <pre aria-label="Example training command"><span className="c">$</span> lerobot-train \{"\n"}    --dataset.repo_id=<span className="s">your-lab/task_refined</span> \{"\n"}    --policy.type=<span className="s">act</span></pre>
            </article>
          </div>
        </section>

        <section className="wrap how">
          <header className="section-head">
            <span className="eyebrow">How it works</span>
            <h2>Raw in. Refined out. <span className="dim">Proven on a robot.</span></h2>
          </header>
          <ol>{HOW.map(([title, text], i) => <li key={title}><span className="num">0{i + 1}</span><h3>{title}</h3><p>{text}</p></li>)}</ol>
        </section>

        <section className="wrap receipt" id="receipt">
          <div className="receipt-card">
            <div>
              <span className="eyebrow">The receipt</span>
              <h2>Every claim ends on a robot.</h2>
              <p>{RECEIPT ? "We trained" : "We will train"} the same policy three times, with the same task, robot and settings, and count the successes. The third run is the control: it shows whether our checks picked the right episodes, or whether any cut would have helped.</p>
            </div>
            <dl>
              {POLICIES.map(([key, name, text]) => (
                <div key={key} className={key}>
                  <dt>{name}<small>{text}</small></dt>
                  <dd>{RECEIPT ? `${RECEIPT[key]} / ${RECEIPT.trials}` : "to be tested"}</dd>
                </div>
              ))}
            </dl>
            <p className="note">{RECEIPT
              ? `Successful trials. ${RECEIPT.policy}, task: ${RECEIPT.task}.`
              : "No robot trials yet. The first test runs at least 50 trials per policy, from five marked start positions, on an SO-101 arm. The result goes here, whatever it shows."}</p>
          </div>
        </section>

        <section className="wrap neutral" id="neutral">
          <header className="section-head">
            <span className="eyebrow">Why neutral</span>
            <h2>We don&apos;t sell data. <span className="dim">We judge it.</span></h2>
            <p>A seller who checks their own data has a reason to like the answer. We own none of the datasets we check, so our verdict reads the same to the team that recorded the data and the team that buys it.</p>
          </header>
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

        <section className="wrap closing">
          <h2>Send us one hour of raw data.</h2>
          <p>In LeRobot v2.1 or v3.0. The first checks are free while we work with our first partners.</p>
          <Link className="button primary" href="/request">Request a data check</Link>
        </section>
      </main>
      <Footer />
    </>
  );
}
